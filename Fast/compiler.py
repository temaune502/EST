import ast
import os
import re
import datetime
from typing import Any, Dict, List, Optional, Set, Union
from vm2 import Bytecode

class Optimizer(ast.NodeTransformer):
    """AST-level optimizations"""
    def visit_BinOp(self, node):
        self.generic_visit(node)
        # Constant Folding: 2 + 3 -> 5
        if isinstance(node.left, ast.Constant) and isinstance(node.right, ast.Constant):
            try:
                if isinstance(node.op, ast.Add): val = node.left.value + node.right.value
                elif isinstance(node.op, ast.Sub): val = node.left.value - node.right.value
                elif isinstance(node.op, ast.Mult): val = node.left.value * node.right.value
                elif isinstance(node.op, ast.Div): val = node.left.value / node.right.value
                elif isinstance(node.op, ast.Pow): val = node.left.value ** node.right.value
                elif isinstance(node.op, ast.FloorDiv): val = node.left.value // node.right.value
                elif isinstance(node.op, ast.Mod): val = node.left.value % node.right.value
                elif isinstance(node.op, ast.LShift): val = node.left.value << node.right.value
                elif isinstance(node.op, ast.RShift): val = node.left.value >> node.right.value
                elif isinstance(node.op, ast.BitOr): val = node.left.value | node.right.value
                elif isinstance(node.op, ast.BitAnd): val = node.left.value & node.right.value
                elif isinstance(node.op, ast.BitXor): val = node.left.value ^ node.right.value
                else: return node
                return ast.Constant(value=val)
            except:
                return node
        return node

    def visit_UnaryOp(self, node):
        self.generic_visit(node)
        # Constant Folding: -5 -> -5, not True -> False
        if isinstance(node.operand, ast.Constant):
            try:
                if isinstance(node.op, ast.USub): val = -node.operand.value
                elif isinstance(node.op, ast.UAdd): val = +node.operand.value
                elif isinstance(node.op, ast.Not): val = not node.operand.value
                elif isinstance(node.op, ast.Invert): val = ~node.operand.value
                else: return node
                return ast.Constant(value=val)
            except:
                return node
        return node

    def visit_Compare(self, node):
        self.generic_visit(node)
        # Constant Folding: 5 > 3 -> True
        if isinstance(node.left, ast.Constant) and len(node.comparators) == 1 and isinstance(node.comparators[0], ast.Constant):
            left = node.left.value
            right = node.comparators[0].value
            op = node.ops[0]
            try:
                if isinstance(op, ast.Eq): val = left == right
                elif isinstance(op, ast.NotEq): val = left != right
                elif isinstance(op, ast.Lt): val = left < right
                elif isinstance(op, ast.LtE): val = left <= right
                elif isinstance(op, ast.Gt): val = left > right
                elif isinstance(op, ast.GtE): val = left >= right
                else: return node
                return ast.Constant(value=val)
            except:
                return node
        return node

    def visit_BoolOp(self, node):
        self.generic_visit(node)
        # Constant Folding: True and False -> False
        if all(isinstance(v, ast.Constant) for v in node.values):
            try:
                res = node.values[0].value
                for i in range(1, len(node.values)):
                    val = node.values[i].value
                    if isinstance(node.op, ast.And): res = res and val
                    elif isinstance(node.op, ast.Or): res = res or val
                return ast.Constant(value=res)
            except:
                return node
        return node

    def visit_If(self, node):
        self.generic_visit(node)
        # Dead Code Elimination: if true: ... else: ...
        if isinstance(node.test, ast.Constant):
            if node.test.value:
                return node.body
            else:
                return node.orelse
        return node

    def visit_While(self, node):
        self.generic_visit(node)
        # Dead Code Elimination: while False: ...
        if isinstance(node.test, ast.Constant) and not node.test.value:
            return []
        return node

class UsageAnalyzer(ast.NodeVisitor):
    """Analyzes which variables and functions are actually used with reference counting"""
    def __init__(self):
        self.defined = {} # name -> count
        self.used = {} # name -> count
        self.namespace_stack = []
        # Mark entry points as used by default
        initial_used = ['main']
        for name in initial_used:
            self.used[name] = 1

    def _mark_used(self, name):
        self.used[name] = self.used.get(name, 0) + 1

    def visit_Name(self, node):
        prefix = ".".join(self.namespace_stack)
        if isinstance(node.ctx, ast.Store):
            self.defined[node.id] = self.defined.get(node.id, 0) + 1
            if prefix:
                full_name = f"{prefix}.{node.id}"
                self.defined[full_name] = self.defined.get(full_name, 0) + 1
        elif isinstance(node.ctx, ast.Load):
            self._mark_used(node.id)
            if prefix:
                self._mark_used(f"{prefix}.{node.id}")
        self.generic_visit(node)

    def visit_Attribute(self, node):
        path = self._get_attribute_path(node)
        if path:
            self._mark_used(path)
            prefix = ".".join(self.namespace_stack)
            if prefix:
                self._mark_used(f"{prefix}.{path}")

            parts = path.split('.')
            if len(parts) > 1:
                self._mark_used(parts[0])
        
        self.generic_visit(node)

    def _get_attribute_path(self, node):
        if isinstance(node, ast.Name):
            return node.id
        if isinstance(node, ast.Attribute):
            base = self._get_attribute_path(node.value)
            if base:
                return f"{base}.{node.attr}"
        return None

    def visit_Call(self, node):
        # Already handled by visit_Name and visit_Attribute via generic_visit
        self.generic_visit(node)

    def visit_ClassDef(self, node):
        self.namespace_stack.append(node.name)
        self.generic_visit(node)
        self.namespace_stack.pop()

    def visit_FunctionDef(self, node):
        # We don't need to do much here, generic_visit will handle the body
        self.generic_visit(node)

    def visit_Assign(self, node):
        # Special case: if we assign to a name that is already in 'used',
        # we must visit the value. If we assign to a name NOT in 'used',
        # we might skip it later, but we need to know if the VALUE uses other things.
        # So we always visit the value.
        self.visit(node.value)
        for target in node.targets:
            self.visit(target)

    def visit_Import(self, node):
        for alias in node.names:
            module_name = alias.name
            filename = module_name + ".fast"
            if os.path.exists(filename):
                with open(filename, 'r', encoding='utf-8') as f:
                    module_source = f.read().expandtabs(4)
                
                # Pre-process enough to get AST
                module_source = re.sub(r'([ \t]*)pyimport\s+([\w.]+)\s+as\s+(\w+)', r'\1\3 = import_module("\2")', module_source)
                def pyimport_repl(match):
                    indent = match.group(1)
                    mod_path = match.group(2)
                    name = mod_path.split('.')[-1]
                    return f'{indent}{name} = import_module("{mod_path}")'
                module_source = re.sub(r'([ \t]*)pyimport\s+([\w.]+)', pyimport_repl, module_source)
                module_source = re.sub(r'([ \t]*)namespace\s+', r'\1class ', module_source)
                module_source = re.sub(r'\btrue\b', 'True', module_source)
                module_source = re.sub(r'\bfalse\b', 'False', module_source)
                module_source = re.sub(r'\bnull\b', 'None', module_source)
                
                try:
                    tree = ast.parse(module_source)
                    # Push module name to namespace stack for usage tracking
                    self.namespace_stack.append(module_name)
                    self.visit(tree)
                    self.namespace_stack.pop()
                except:
                    # If it fails to parse here, it will fail during compilation anyway
                    pass

class PeepholeOptimizer:
    """Bytecode-level optimizations for Register VM"""
    @staticmethod
    def optimize(code):
        if not code:
            return code
        
        # Opcode to argument count mapping
        INSTR_ARGS = {
            'LOAD_CONST': 2, 'LOAD_NAME': 2, 'STORE_NAME': 2,
            'LOAD_ATTR': 3, 'STORE_ATTR': 3, 'LOAD_GLOBAL': 2, 'STORE_GLOBAL': 2,
            'BIN_OP': 4, 'UNARY_OP': 3, 'CALL': 3, 'RETURN': 1,
            'JUMP': 1, 'JUMP_IF_FALSE': 2, 'JUMP_IF_TRUE': 2,
            'GET_ITER': 2, 'FOR_ITER': 3, 'BUILD_LIST': 3, 'BUILD_MAP': 3,
            'MOVE': 2, 'SETUP_EXCEPT': 1, 'POP_BLOCK': 0, 'FETCH_EXCEPTION': 1,
            'RAISE_EXCEPTION': 1, 'MAKE_FUNCTION': 4, 'BUILD_NAMESPACE': 2,
            'ENTER_NAMESPACE': 1, 'EXIT_NAMESPACE': 0, 'MARK_GLOBAL': 1,
            'CHECK_TYPE': 2, 'IS_INSTANCE': 3, 'UNPACK_SEQUENCE': 3, 'BINARY_SUBSCR': 3, 'STORE_SUBSCR': 3,
            'DELETE_NAME': 1, 'DELETE_SUBSCR': 2, 'DELETE_ATTR': 2
        }
        
        IS_JUMP = {'JUMP', 'JUMP_IF_FALSE', 'JUMP_IF_TRUE', 'FOR_ITER', 'SETUP_EXCEPT'}

        optimized = list(code)
        changed = True
        
        while changed:
            changed = False
            i = 0
            while i < len(optimized):
                instr = optimized[i]
                arg_count = INSTR_ARGS.get(instr, 0)
                
                # Pattern 1: JUMP to next instruction
                if instr == 'JUMP' and i + 2 < len(optimized):
                    target = optimized[i+1]
                    if target == i + 2:
                        del optimized[i:i+2]
                        PeepholeOptimizer._update_jumps(optimized, i, 2, INSTR_ARGS)
                        changed = True
                        continue

                # Pattern 2: Jump to Jump optimization
                if instr in IS_JUMP:
                    # Target is the last argument for these jumps
                    target_idx = i + arg_count
                    target = optimized[target_idx]
                    
                    if target < len(optimized) and optimized[target] == 'JUMP':
                        new_target = optimized[target + 1]
                        if new_target != target:
                            optimized[target_idx] = new_target
                            changed = True
                            # Continue to next instruction

                # Pattern 3: MOVE R(x), R(x) optimization
                if instr == 'MOVE':
                    dst = optimized[i+1]
                    src = optimized[i+2]
                    if dst == src:
                        del optimized[i:i+3]
                        PeepholeOptimizer._update_jumps(optimized, i, 3, INSTR_ARGS)
                        changed = True
                        continue
                
                i += 1 + arg_count
            
        return optimized

    @staticmethod
    def _update_jumps(optimized, removed_at, count, instr_args):
        IS_JUMP = {'JUMP', 'JUMP_IF_FALSE', 'JUMP_IF_TRUE', 'FOR_ITER', 'SETUP_EXCEPT'}
        
        j = 0
        while j < len(optimized):
            instr = optimized[j]
            arg_count = instr_args.get(instr, 0)
            
            if instr in IS_JUMP:
                target_idx = j + arg_count
                target = optimized[target_idx]
                if target > removed_at:
                    optimized[target_idx] = max(removed_at, target - count)
            
            j += 1 + arg_count

class Compiler(ast.NodeVisitor):
    def __init__(self, used_names=None, runtime=None):
        self.code = []
        self.constants = []
        self.names = []
        self.constant_map = {}
        self.name_map = {}
        self.runtime = runtime
        self.used_names = used_names # If provided, only compile used things
        self.namespace_stack = []
        self.included_files = set()
        self.labels = {}
        self.reg_count = 0 # Next available register

    def next_reg(self):
        reg = self.reg_count
        self.reg_count += 1
        return reg

    def get_const(self, val):
        key = (type(val), val)
        if key not in self.constant_map:
            self.constant_map[key] = len(self.constants)
            self.constants.append(val)
        return self.constant_map[key]

    def get_name(self, name):
        if name not in self.name_map:
            self.name_map[name] = len(self.names)
            self.names.append(name)
        return self.name_map[name]

    def visit_Expr(self, node):
        return self.visit(node.value)

    def _has_side_effects(self, node):
        """Checks if an expression might have side effects"""
        if isinstance(node, ast.Call):
            # Special case: import_module IS a side effect we want to keep
            if isinstance(node.func, ast.Name) and node.func.id == 'import_module':
                return True
            return True
        if isinstance(node, ast.Attribute):
            return self._has_side_effects(node.value)
        if isinstance(node, ast.BinOp):
            return self._has_side_effects(node.left) or self._has_side_effects(node.right)
        if isinstance(node, ast.UnaryOp):
            return self._has_side_effects(node.operand)
        if isinstance(node, (ast.List, ast.Tuple)):
            return any(self._has_side_effects(e) for e in node.elts)
        if isinstance(node, ast.Dict):
            return any(self._has_side_effects(k) or self._has_side_effects(v) for k, v in zip(node.keys, node.values))
        return False

    def _handle_unpacking(self, target, val_reg):
        if isinstance(target, (ast.Tuple, ast.List)):
            count = len(target.elts)
            start_reg = self.next_reg()
            # Reserve registers for elements
            for _ in range(count - 1):
                self.next_reg()
            
            self.code.append('UNPACK_SEQUENCE')
            self.code.append(val_reg)
            self.code.append(start_reg)
            self.code.append(count)
            
            for i, elt in enumerate(target.elts):
                self._handle_unpacking(elt, start_reg + i)
        elif isinstance(target, ast.Name):
            self.code.append('STORE_NAME')
            self.code.append(self.get_name(target.id))
            self.code.append(val_reg)
        elif isinstance(target, ast.Attribute):
            obj_reg = self.visit(target.value)
            self.code.append('STORE_ATTR')
            self.code.append(obj_reg)
            self.code.append(self.get_name(target.attr))
            self.code.append(val_reg)
        elif isinstance(target, ast.Subscript):
            obj_reg = self.visit(target.value)
            idx_reg = self.visit(target.slice)
            self.code.append('STORE_SUBSCR')
            self.code.append(obj_reg)
            self.code.append(idx_reg)
            self.code.append(val_reg)

    def visit_Assign(self, node):
        val_reg = self.visit(node.value)
        for target in node.targets:
            self._handle_unpacking(target, val_reg)

    def visit_UnaryOp(self, node):
        operand_reg = self.visit(node.operand)
        dst = self.next_reg()
        
        op_map = {
            ast.UAdd: '+', ast.USub: '-', ast.Not: 'not', ast.Invert: '~'
        }
        
        # We can reuse BIN_OP for unary if we want, or add UNARY_OP to VM
        # For now, let's assume we'll add UNARY_OP to vm2.py
        self.code.append('UNARY_OP')
        self.code.append(dst)
        self.code.append(operand_reg)
        self.code.append(op_map[type(node.op)])
        return dst

    def visit_Tuple(self, node):
        if isinstance(node.ctx, ast.Store):
            # Unpacking
            # We don't have UNPACK_SEQUENCE in vm2.py yet
            # It should take: src_reg, start_dst_reg, count
            pass # Handle in visit_Assign/visit_For
        else:
            # Building a tuple (represented as list in this VM)
            # Ensure elements are in consecutive registers
            start_reg = self.reg_count
            for elt in node.elts:
                reg = self.visit(elt)
                # If not in consecutive register, move it
                # For simplicity in this prototype, we'll just visit and assume
                # a more complex register allocator would handle this.
            
            dst = self.next_reg()
            self.code.append('BUILD_LIST')
            self.code.append(dst)
            self.code.append(start_reg)
            self.code.append(len(node.elts))
            return dst

    def visit_List(self, node):
        if isinstance(node.ctx, ast.Store):
            pass # Handle in visit_Assign/visit_For
        else:
            # Building a list
            # We want elements in consecutive registers starting from self.reg_count
            # But self.visit(elt) might use multiple registers.
            # So we collect them first.
            regs = [self.visit(elt) for elt in node.elts]
            
            # Now move them to a consecutive block if needed
            start_reg = self.next_reg()
            # Ensure we have space for all elements
            for _ in range(len(node.elts) - 1):
                self.next_reg()
            
            for i, reg in enumerate(regs):
                target = start_reg + i
                if reg != target:
                    self.code.append('MOVE')
                    self.code.append(target)
                    self.code.append(reg)
            
            dst = self.next_reg()
            self.code.append('BUILD_LIST')
            self.code.append(dst)
            self.code.append(start_reg)
            self.code.append(len(node.elts))
            return dst

    def visit_AnnAssign(self, node):
        # Annotated assignment: x: int = 5
        if self.used_names is not None:
            if isinstance(node.target, ast.Name) and node.target.id not in self.used_names:
                if node.value:
                    self.visit(node.value)
                return

        if node.value:
            val_reg = self.visit(node.value)
            
            # Emit CHECK_TYPE if annotation is a simple name
            if isinstance(node.annotation, ast.Name):
                self.code.append('CHECK_TYPE')
                self.code.append(val_reg)
                self.code.append(self.get_name(node.annotation.id))
            
            # Use _handle_unpacking to support Name, Attribute, Subscript
            self._handle_unpacking(node.target, val_reg)

    def visit_Call(self, node):
        func_reg = self.visit(node.func)
        
        # In a real register allocator, we'd ensure args are in consecutive registers
        # For this prototype, we'll MOVE them to a new block of registers
        # The VM expects args starting at func_reg + 1
        for i, arg in enumerate(node.args):
            arg_reg = self.visit(arg)
            target_reg = func_reg + 1 + i
            # If the argument is already in the correct register, we don't need a MOVE
            if arg_reg != target_reg:
                self.code.append('MOVE')
                self.code.append(target_reg)
                self.code.append(arg_reg)
            
            # Ensure next_reg doesn't skip these
            while self.reg_count <= target_reg:
                self.next_reg()
        
        dst = self.next_reg()
        self.code.append('CALL')
        self.code.append(dst)
        self.code.append(func_reg)
        self.code.append(len(node.args))
        return dst

    def visit_FunctionDef(self, node):
        # Skip if function is not used (and it's not 'main')
        if self.used_names is not None and node.name != 'main':
            # Check if either the base name or the full name (if in namespace) is used
            full_name = ".".join(self.namespace_stack + [node.name])
            if self.used_names.get(node.name, 0) == 0 and self.used_names.get(full_name, 0) == 0:
                return

        # 1. Compile function body in a separate compiler instance
        sub_compiler = Compiler()
        
        # We need to visit body statements
        # Add type checks for arguments if they have annotations
        for arg in node.args.args:
            if arg.annotation and isinstance(arg.annotation, ast.Name):
                # In register VM, arguments are in registers 0..N-1
                # But here we don't know the register layout yet for the function body
                # For now, let's assume we need to load the name to check it
                # TODO: Optimize this to check registers directly
                val_reg = sub_compiler.visit(ast.Name(id=arg.arg, ctx=ast.Load()))
                sub_compiler.code.append('CHECK_TYPE')
                sub_compiler.code.append(val_reg)
                sub_compiler.code.append(sub_compiler.get_name(arg.annotation.id))

        for stmt in node.body:
            sub_compiler.visit(stmt)
        
        # Add implicit return None
        none_reg = sub_compiler.next_reg()
        sub_compiler.code.append('LOAD_CONST')
        sub_compiler.code.append(none_reg)
        sub_compiler.code.append(sub_compiler.get_const(None))
        sub_compiler.code.append('RETURN')
        sub_compiler.code.append(none_reg)
        
        # Apply Peephole optimization to function body
        sub_compiler.code = PeepholeOptimizer.optimize(sub_compiler.code)
        
        func_bytecode = Bytecode(sub_compiler.code, sub_compiler.constants, sub_compiler.names)
        
        # 2. Argument names
        arg_names = tuple(arg.arg for arg in node.args.args)
        
        # Record label for viewer
        full_func_name = ".".join(self.namespace_stack + [node.name])
        self.labels[full_func_name] = len(self.code)
        
        # Load argument names and bytecode as constants
        arg_names_reg = self.next_reg()
        self.code.append('LOAD_CONST')
        self.code.append(arg_names_reg)
        self.code.append(self.get_const(arg_names))
        
        bc_reg = self.next_reg()
        self.code.append('LOAD_CONST')
        self.code.append(bc_reg)
        self.code.append(self.get_const(func_bytecode))
        
        # 4. Create function object
        dst = self.next_reg()
        self.code.append('MAKE_FUNCTION')
        self.code.append(dst)
        self.code.append(self.get_name(node.name))
        self.code.append(arg_names_reg)
        self.code.append(bc_reg)
        
        # 5. Store function in a name
        self.code.append('STORE_NAME')
        self.code.append(self.get_name(node.name))
        self.code.append(dst)
        return dst

    def visit_Return(self, node):
        if node.value:
            val_reg = self.visit(node.value)
        else:
            val_reg = self.next_reg()
            self.code.append('LOAD_CONST')
            self.code.append(val_reg)
            self.code.append(self.get_const(None))
        self.code.append('RETURN')
        self.code.append(val_reg)
        return val_reg

    def visit_Name(self, node):
        if isinstance(node.ctx, ast.Load):
            dst = self.next_reg()
            self.code.append('LOAD_NAME')
            self.code.append(dst)
            self.code.append(self.get_name(node.id))
            return dst
        return node.id # Return name for Store context

    def visit_Attribute(self, node):
        obj_reg = self.visit(node.value)
        dst = self.next_reg()
        self.code.append('LOAD_ATTR')
        self.code.append(dst)
        self.code.append(obj_reg)
        self.code.append(self.get_name(node.attr))
        return dst

    def visit_Subscript(self, node):
        if isinstance(node.ctx, ast.Store):
            # This is handled in visit_Assign
            return
        
        obj_reg = self.visit(node.value)
        idx_reg = self.visit(node.slice)
        dst = self.next_reg()
        self.code.append('BINARY_SUBSCR')
        self.code.append(dst)
        self.code.append(obj_reg)
        self.code.append(idx_reg)
        return dst

    def visit_Dict(self, node):
        # Similar to list, we want keys and values in consecutive registers
        # For simplicity, we'll use: BUILD_MAP dst, start_reg, pair_count
        # where start_reg has [key1, val1, key2, val2, ...]
        
        regs = []
        for k, v in zip(node.keys, node.values):
            regs.append(self.visit(k))
            regs.append(self.visit(v))
            
        start_reg = self.next_reg()
        for _ in range(len(regs) - 1):
            self.next_reg()
            
        for i, reg in enumerate(regs):
            target = start_reg + i
            if reg != target:
                self.code.append('MOVE')
                self.code.append(target)
                self.code.append(reg)
                
        dst = self.next_reg()
        self.code.append('BUILD_MAP')
        self.code.append(dst)
        self.code.append(start_reg)
        self.code.append(len(node.keys))
        return dst

    def visit_Constant(self, node):
        dst = self.next_reg()
        self.code.append('LOAD_CONST')
        self.code.append(dst)
        self.code.append(self.get_const(node.value))
        return dst

    def visit_JoinedStr(self, node):
        # f-string: compile to string concatenation
        if not node.values:
            dst = self.next_reg()
            self.code.append('LOAD_CONST')
            self.code.append(dst)
            self.code.append(self.get_const(""))
            return dst
        
        # Start with the first value
        current_reg = self.visit(node.values[0])
        
        for value in node.values[1:]:
            next_reg = self.visit(value)
            dst = self.next_reg()
            self.code.append('BIN_OP')
            self.code.append(dst)
            self.code.append(current_reg)
            self.code.append(next_reg)
            self.code.append('+')
            current_reg = dst
            
        return current_reg

    def visit_FormattedValue(self, node):
        # For now, just visit the value and call str() on it
        val_reg = self.visit(node.value)
        
        # Load str function
        str_func_reg = self.next_reg()
        self.code.append('LOAD_NAME')
        self.code.append(str_func_reg)
        self.code.append(self.get_name('str'))
        
        # Call str(val)
        # VM expects args at str_func_reg + 1
        arg_reg = str_func_reg + 1
        if val_reg != arg_reg:
            self.code.append('MOVE')
            self.code.append(arg_reg)
            self.code.append(val_reg)
        
        # Ensure next_reg knows about arg_reg
        while self.reg_count <= arg_reg:
            self.next_reg()
            
        dst = self.next_reg()
        self.code.append('CALL')
        self.code.append(dst)
        self.code.append(str_func_reg)
        self.code.append(1)
        return dst

    def visit_BinOp(self, node):
        left_reg = self.visit(node.left)
        right_reg = self.visit(node.right)
        dst = self.next_reg()
        
        op_map = {
            ast.Add: '+', ast.Sub: '-', ast.Mult: '*', ast.Div: '/', 
            ast.Mod: '%', ast.Pow: '**', ast.FloorDiv: '//',
            ast.BitOr: '|', ast.BitAnd: '&', ast.BitXor: '^',
            ast.LShift: '<<', ast.RShift: '>>'
        }
        
        self.code.append('BIN_OP')
        self.code.append(dst)
        self.code.append(left_reg)
        self.code.append(right_reg)
        self.code.append(op_map[type(node.op)])
        return dst

    def visit_BoolOp(self, node):
        dst = self.next_reg()
        jump_indices = []
        
        is_and = isinstance(node.op, ast.And)
        jump_instr = 'JUMP_IF_FALSE' if is_and else 'JUMP_IF_TRUE'
        
        for i, value in enumerate(node.values):
            val_reg = self.visit(value)
            
            # Move value to destination register if it's not already there
            if val_reg != dst:
                self.code.append('MOVE')
                self.code.append(dst)
                self.code.append(val_reg)
            
            # If not the last value, add a short-circuit jump
            if i < len(node.values) - 1:
                self.code.append(jump_instr)
                self.code.append(dst)
                jump_indices.append(len(self.code))
                self.code.append(0) # placeholder
                
        # Fill in jump targets
        end_pos = len(self.code)
        for idx in jump_indices:
            self.code[idx] = end_pos
            
        return dst

    def visit_Compare(self, node):
        left_reg = self.visit(node.left)
        # Simplified: handle only one comparison
        right_reg = self.visit(node.comparators[0])
        dst = self.next_reg()
        
        op_map = {
            ast.Eq: '==', ast.NotEq: '!=', ast.Lt: '<', 
            ast.LtE: '<=', ast.Gt: '>', ast.GtE: '>=', ast.In: 'in'
        }
        
        self.code.append('BIN_OP')
        self.code.append(dst)
        self.code.append(left_reg)
        self.code.append(right_reg)
        self.code.append(op_map[type(node.ops[0])])
        return dst

    def visit_If(self, node):
        test_reg = self.visit(node.test)
        self.code.append('JUMP_IF_FALSE')
        self.code.append(test_reg)
        jump_to_else = len(self.code)
        self.code.append(0) # placeholder

        for stmt in node.body:
            self.visit(stmt)
        
        if node.orelse:
            self.code.append('JUMP')
            jump_to_end = len(self.code)
            self.code.append(0) # placeholder
            
            self.code[jump_to_else] = len(self.code)
            for stmt in node.orelse:
                self.visit(stmt)
            self.code[jump_to_end] = len(self.code)
        else:
            self.code[jump_to_else] = len(self.code)

    def visit_Try(self, node):
        # 1. Setup exception handler
        self.code.append('SETUP_EXCEPT')
        handler_pos_idx = len(self.code)
        self.code.append(0) # placeholder for handler pc
        
        # 2. Visit try body
        for stmt in node.body:
            self.visit(stmt)
            
        # 3. If try body finishes without exception, pop the block and jump to end
        self.code.append('POP_BLOCK')
        self.code.append('JUMP')
        jump_to_end_indices = []
        jump_to_end_indices.append(len(self.code))
        self.code.append(0) # placeholder
        
        # 4. Handler starts here
        self.code[handler_pos_idx] = len(self.code)
        
        exc_reg = self.next_reg()
        self.code.append('FETCH_EXCEPTION')
        self.code.append(exc_reg)
        
        for handler in node.handlers:
            # If handler has a type (e.g., except TypeError:)
            if handler.type:
                # Handle tuple of types if needed, but for now assume single type or Name
                type_name = None
                if isinstance(handler.type, ast.Name):
                    type_name = handler.type.id
                
                if type_name:
                    is_inst_reg = self.next_reg()
                    self.code.append('IS_INSTANCE')
                    self.code.append(is_inst_reg)
                    self.code.append(exc_reg)
                    self.code.append(self.get_name(type_name))
                    
                    self.code.append('JUMP_IF_FALSE')
                    self.code.append(is_inst_reg)
                    next_handler_idx = len(self.code)
                    self.code.append(0) # placeholder
                else:
                    # Complex type expression, not supported yet
                    next_handler_idx = None
            else:
                # Catch-all: except:
                next_handler_idx = None

            # If user used 'except Exception as e:'
            if handler.name:
                self.code.append('STORE_NAME')
                self.code.append(self.get_name(handler.name))
                self.code.append(exc_reg)
            
            for stmt in handler.body:
                self.visit(stmt)
            
            # After handler body, jump to end of try/except
            self.code.append('JUMP')
            jump_to_end_indices.append(len(self.code))
            self.code.append(0) # placeholder
            
            if next_handler_idx is not None:
                self.code[next_handler_idx] = len(self.code)
        
        # If no handler matched, re-raise
        if node.handlers and node.handlers[-1].type is not None:
            self.code.append('RAISE_EXCEPTION')
            self.code.append(exc_reg)

        # 5. End of try/except
        end_pos = len(self.code)
        for idx in jump_to_end_indices:
            self.code[idx] = end_pos

    def visit_Raise(self, node):
        if node.exc:
            exc_reg = self.visit(node.exc)
        else:
            # Re-raise: fetch current exception
            exc_reg = self.next_reg()
            self.code.append('FETCH_EXCEPTION')
            self.code.append(exc_reg)
            
        self.code.append('RAISE_EXCEPTION')
        self.code.append(exc_reg)

    def visit_While(self, node):
        start_pos = len(self.code)
        test_reg = self.visit(node.test)
        
        self.code.append('JUMP_IF_FALSE')
        self.code.append(test_reg)
        jump_idx = len(self.code)
        self.code.append(0) # placeholder

        for stmt in node.body:
            self.visit(stmt)
            
        self.code.append('JUMP')
        self.code.append(start_pos)
        
        self.code[jump_idx] = len(self.code)

    def visit_For(self, node):
        iter_reg = self.visit(node.iter)
        iterator_reg = self.next_reg()
        self.code.append('GET_ITER')
        self.code.append(iterator_reg)
        self.code.append(iter_reg)
        
        start_pos = len(self.code)
        
        val_reg = self.next_reg()
        self.code.append('FOR_ITER')
        self.code.append(val_reg)
        self.code.append(iterator_reg)
        jump_idx = len(self.code)
        self.code.append(0) # placeholder
        
        # Assign target
        self._handle_unpacking(node.target, val_reg)
        
        for stmt in node.body:
            self.visit(stmt)
            
        self.code.append('JUMP')
        self.code.append(start_pos)
        
        self.code[jump_idx] = len(self.code)

    def visit_Delete(self, node):
        for target in node.targets:
            if isinstance(target, ast.Name):
                self.code.append('DELETE_NAME')
                self.code.append(self.get_name(target.id))
            elif isinstance(target, ast.Subscript):
                obj_reg = self.visit(target.value)
                idx_reg = self.visit(target.slice)
                self.code.append('DELETE_SUBSCR')
                self.code.append(obj_reg)
                self.code.append(idx_reg)
            elif isinstance(target, ast.Attribute):
                obj_reg = self.visit(target.value)
                self.code.append('DELETE_ATTR')
                self.code.append(obj_reg)
                self.code.append(self.get_name(target.attr))

    def visit_ClassDef(self, node):
        # Handle namespaces (which are pre-processed to classes)
        if self.used_names is not None:
            full_name = ".".join(self.namespace_stack + [node.name])
            if self.used_names.get(node.name, 0) == 0 and self.used_names.get(full_name, 0) == 0:
                return

        # 1. Build namespace object
        dst = self.next_reg()
        self.code.append('BUILD_NAMESPACE')
        self.code.append(dst)
        self.code.append(self.get_name(node.name))
        
        # 2. Enter namespace
        self.code.append('ENTER_NAMESPACE')
        self.code.append(dst)
        
        # 3. Visit body
        self.namespace_stack.append(node.name)
        for item in node.body:
            self.visit(item)
        self.namespace_stack.pop()
            
        # 4. Exit namespace
        self.code.append('EXIT_NAMESPACE')
        
        # 5. Store namespace object in global/local scope
        self.code.append('STORE_NAME')
        self.code.append(self.get_name(node.name))
        self.code.append(dst)
        return dst

    def visit_Import(self, node):
        for alias in node.names:
            module_name = alias.name
            
            # Пошук файлу .fast через runtime або напряму
            found_path = None
            if self.runtime:
                found_path = self.runtime.resolve_fast_module(module_name)
            else:
                # Fallback для зворотної сумісності
                filename = module_name + ".fast"
                if os.path.exists(filename):
                    found_path = filename
            
            if found_path:
                self.included_files.add(os.path.abspath(found_path))
                with open(found_path, 'r', encoding='utf-8') as f:
                    module_source = f.read().expandtabs(4)
                
                # Pre-process module source
                import re
                module_source = re.sub(r'([ \t]*)pyimport\s+([\w.]+)\s+as\s+(\w+)', r'\1\3 = import_module("\2")', module_source)
                
                def pyimport_repl(match):
                    indent = match.group(1)
                    mod_path = match.group(2)
                    name = mod_path.split('.')[-1]
                    return f'{indent}{name} = import_module("{mod_path}")'
                
                module_source = re.sub(r'([ \t]*)pyimport\s+([\w.]+)', pyimport_repl, module_source)
                module_source = re.sub(r'([ \t]*)namespace\s+', r'\1class ', module_source)
                module_source = re.sub(r'\btrue\b', 'True', module_source)
                module_source = re.sub(r'\bfalse\b', 'False', module_source)
                module_source = re.sub(r'\bnull\b', 'None', module_source)
                
                # Support for '!' as 'not'
                def replace_bang(match):
                    content = match.group(0)
                    if content.startswith(('"', "'")):
                        return content
                    if content == '!=':
                        return content
                    return ' not '
                
                module_source = re.sub(r'(?:"[^"]*"|\'[^\']*\'|!=|!)', replace_bang, module_source)
                
                # 1. Build namespace for the module
                dst = self.next_reg()
                self.code.append('BUILD_NAMESPACE')
                self.code.append(dst)
                self.code.append(self.get_name(module_name))
                
                # 2. Enter namespace
                self.code.append('ENTER_NAMESPACE')
                self.code.append(dst)
                
                # Visit module source
                tree = ast.parse(module_source)
                self.namespace_stack.append(module_name)
                
                # ПРИМУСОВО вимикаємо used_names для модулів.
                # Оскільки ми не робимо повний аналіз залежностей між функціями модуля,
                # безпечніше включити весь вміст модуля, якщо він був імпортований.
                old_used_names = self.used_names
                self.used_names = None
                
                for m_node in tree.body:
                    self.visit(m_node)
                
                self.used_names = old_used_names
                self.namespace_stack.pop()
                
                # 3. Exit namespace
                self.code.append('EXIT_NAMESPACE')
                
                # 4. Store module namespace
                self.code.append('STORE_NAME')
                self.code.append(self.get_name(module_name))
                self.code.append(dst)
            else:
                raise ImportError(f"Fast module '{module_name}' not found. Use 'pyimport' for Python modules.")

    def visit_Global(self, node):
        for name in node.names:
            # In register VM, we might need a different way to handle globals
            # For now, we'll keep the MARK_GLOBAL instruction
            self.code.append('MARK_GLOBAL')
            self.code.append(self.get_name(name))

    def compile(self, source, optimize=True):
        source = source.expandtabs(4)
        # Pre-process
        # 1. Handle 'pyimport' for Python modules
        source = re.sub(r'([ \t]*)pyimport\s+([\w.]+)\s+as\s+(\w+)', r'\1\3 = import_module("\2")', source)
        def pyimport_repl(match):
            indent = match.group(1)
            mod_path = match.group(2)
            name = mod_path.split('.')[-1]
            return f'{indent}{name} = import_module("{mod_path}")'
        source = re.sub(r'([ \t]*)pyimport\s+([\w.]+)', pyimport_repl, source)
        source = re.sub(r'([ \t]*)namespace\s+', r'\1class ', source)
        source = re.sub(r'\btrue\b', 'True', source)
        source = re.sub(r'\bfalse\b', 'False', source)
        source = re.sub(r'\bnull\b', 'None', source)
        
        # Support for '!' as 'not'
        # We replace '!' with ' not ' but carefully to avoid replacing in strings and '!='
        def replace_bang(match):
            content = match.group(0)
            if content.startswith(('"', "'")):
                return content
            if content == '!=':
                return content
            return ' not '
        
        source = re.sub(r'(?:"[^"]*"|\'[^\']*\'|!=|!)', replace_bang, source)
        
        tree = ast.parse(source)
        
        # 1. AST Optimization (Constant Folding, DCE)
        if optimize:
            optimizer = Optimizer()
            tree = optimizer.visit(tree)
            
            # 2. Usage Analysis
            analyzer = UsageAnalyzer()
            analyzer.visit(tree)
            # If we already have used_names (e.g. from a parent scope), combine them
            if self.used_names is not None:
                self.used_names.update(analyzer.used)
            else:
                self.used_names = analyzer.used
        else:
            self.used_names = None
        
        # 3. Compilation
        for node in tree.body:
            self.visit(node)
        
        # Add implicit return for main script
        ret_reg = self.next_reg()
        self.code.append('LOAD_CONST')
        self.code.append(ret_reg)
        self.code.append(self.get_const(None))
        self.code.append('RETURN')
        self.code.append(ret_reg)
        
        # 4. Peephole Optimization
        if optimize:
            self.code = PeepholeOptimizer.optimize(self.code)
        
        metadata = {
            "version": "0.4.0-reg",
            "compilation_time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "included_files": list(self.included_files),
            "compilation_path": os.getcwd(),
            "labels": self.labels
        }
        
        return Bytecode(self.code, self.constants, self.names, metadata=metadata)

def compile_dsl(source):
    # Call the class-based compiler to maintain consistency
    return Compiler().compile(source)
