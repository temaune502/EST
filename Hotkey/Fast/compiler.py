import ast
import os
import re
import datetime
from typing import Any, Dict, List, Optional, Set, Union
from vm import Bytecode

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
                else: return node
                return ast.Constant(value=val)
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
                    module_source = f.read()
                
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
    """Bytecode-level optimizations"""
    @staticmethod
    def optimize(code):
        if not code:
            return code
        
        # Opcodes that have an argument
        HAS_ARG = {
            'PUSH_CONST', 'LOAD_NAME', 'STORE_NAME', 'LOAD_ATTR', 'STORE_ATTR',
            'CALL_FUNCTION', 'MAKE_FUNCTION', 'BUILD_LIST', 'BINARY_OP',
            'JUMP_ABSOLUTE', 'POP_JUMP_IF_FALSE', 'MARK_GLOBAL', 'SETUP_EXCEPT',
            'BUILD_NAMESPACE', 'CHECK_TYPE', 'UNPACK_SEQUENCE', 'BUILD_MAP',
            'CALL_FUNCTION_KW', 'FOR_ITER'
        }
        # Opcodes that are jumps
        IS_JUMP = {'JUMP_ABSOLUTE', 'POP_JUMP_IF_FALSE'}

        optimized = list(code)
        changed = True
        
        while changed:
            changed = False
            i = 0
            while i < len(optimized):
                instr = optimized[i]
                
                # Pattern 1: PUSH_CONST followed by POP_TOP
                if instr == 'PUSH_CONST' and i + 2 < len(optimized) and optimized[i+2] == 'POP_TOP':
                    # We need to check if any jump points to i or i+1 or i+2
                    # For simplicity, let's only remove if it's not a jump target
                    # But we don't track jump targets easily.
                    # Let's instead update ALL jumps in the code.
                    
                    # Remove PUSH_CONST, arg, and POP_TOP (3 elements)
                    del optimized[i:i+3]
                    
                    # Update all jumps
                    j = 0
                    while j < len(optimized):
                        if optimized[j] in IS_JUMP:
                            target = optimized[j+1]
                            if target > i:
                                optimized[j+1] = max(i, target - 3)
                        
                        if optimized[j] in HAS_ARG:
                            j += 2
                        else:
                            j += 1
                    
                    changed = True
                    # Don't increment i, check the same position again
                    continue
                
                # Pattern 2: JUMP_ABSOLUTE to next instruction
                if instr == 'JUMP_ABSOLUTE' and i + 1 < len(optimized):
                    target = optimized[i+1]
                    if target == i + 2:
                        del optimized[i:i+2]
                        
                        # Update all jumps
                        j = 0
                        while j < len(optimized):
                            if optimized[j] in IS_JUMP:
                                t = optimized[j+1]
                                if t > i:
                                    optimized[j+1] = max(i, t - 2)
                            
                            if optimized[j] in HAS_ARG:
                                j += 2
                            else:
                                j += 1
                        
                        changed = True
                        continue

                if instr in HAS_ARG:
                    i += 2
                else:
                    i += 1
            
        return optimized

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

    def get_const(self, val):
        if val not in self.constant_map:
            self.constant_map[val] = len(self.constants)
            self.constants.append(val)
        return self.constant_map[val]

    def get_name(self, name):
        if name not in self.name_map:
            self.name_map[name] = len(self.names)
            self.names.append(name)
        return self.name_map[name]

    def visit_Expr(self, node):
        self.visit(node.value)
        self.code.append('POP_TOP')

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

    def visit_Assign(self, node):
        # Only compile assignments to used variables
        if self.used_names is not None:
            # Check if any of the targets are used
            any_used = False
            prefix = ".".join(self.namespace_stack)
            for target in node.targets:
                if isinstance(target, ast.Name):
                    full_name = f"{prefix}.{target.id}" if prefix else target.id
                    if self.used_names.get(target.id, 0) > 0 or self.used_names.get(full_name, 0) > 0:
                        any_used = True
                        break
                elif isinstance(target, (ast.Attribute, ast.Subscript, ast.Tuple, ast.List)):
                    any_used = True 
                    break
            
            if not any_used:
                is_import = False
                if isinstance(node.value, ast.Call) and isinstance(node.value.func, ast.Name) and node.value.func.id == 'import_module':
                    is_import = True
                
                if is_import:
                    any_used = True 
                elif self._has_side_effects(node.value):
                    self.visit(node.value)
                    self.code.append('POP_TOP')
                    return
                else:
                    return

        self.visit(node.value)
        
        # Handle multiple targets: x = y = 5
        for i, target in enumerate(node.targets):
            if i < len(node.targets) - 1:
                self.code.append('DUP_TOP')
            self.visit(target)

    def visit_Tuple(self, node):
        if isinstance(node.ctx, ast.Store):
            self.code.append('UNPACK_SEQUENCE')
            self.code.append(len(node.elts))
            for elt in node.elts:
                self.visit(elt)
        else:
            for elt in node.elts:
                self.visit(elt)
            self.code.append('BUILD_LIST') # We use BUILD_LIST for tuples too in this VM
            self.code.append(len(node.elts))

    def visit_List(self, node):
        if isinstance(node.ctx, ast.Store):
            self.code.append('UNPACK_SEQUENCE')
            self.code.append(len(node.elts))
            for elt in node.elts:
                self.visit(elt)
        else:
            for elt in node.elts:
                self.visit(elt)
            self.code.append('BUILD_LIST')
            self.code.append(len(node.elts))

    def visit_AnnAssign(self, node):
        # Annotated assignment: x: int = 5
        if self.used_names is not None:
            if isinstance(node.target, ast.Name) and node.target.id not in self.used_names:
                if node.value:
                    self.visit(node.value)
                    self.code.append('POP_TOP')
                return

        if node.value:
            self.visit(node.value)
            if isinstance(node.target, ast.Name):
                # Emit CHECK_TYPE if annotation is a simple name
                if isinstance(node.annotation, ast.Name):
                    self.code.append('CHECK_TYPE')
                    self.code.append(self.get_name(node.annotation.id))
                
                self.code.append('STORE_NAME')
                self.code.append(self.get_name(node.target.id))

    def visit_Call(self, node):
        self.visit(node.func)
        for arg in node.args:
            self.visit(arg)
        
        if node.keywords:
            # Handle keyword arguments
            for kw in node.keywords:
                self.code.append('PUSH_CONST')
                self.code.append(self.get_const(kw.arg))
                self.visit(kw.value)
            
            self.code.append('BUILD_MAP')
            self.code.append(len(node.keywords))
            
            self.code.append('CALL_FUNCTION_KW')
            self.code.append(len(node.args))
        else:
            self.code.append('CALL_FUNCTION')
            self.code.append(len(node.args))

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
                sub_compiler.code.append('LOAD_NAME')
                sub_compiler.code.append(sub_compiler.get_name(arg.arg))
                sub_compiler.code.append('CHECK_TYPE')
                sub_compiler.code.append(sub_compiler.get_name(arg.annotation.id))
                sub_compiler.code.append('POP_TOP') # We don't need the value anymore

        for stmt in node.body:
            sub_compiler.visit(stmt)
        sub_compiler.code.append('PUSH_CONST')
        sub_compiler.code.append(sub_compiler.get_const(None))
        sub_compiler.code.append('RETURN_VALUE')
        
        # Apply Peephole optimization to function body
        sub_compiler.code = PeepholeOptimizer.optimize(sub_compiler.code)
        
        func_bytecode = Bytecode(sub_compiler.code, sub_compiler.constants, sub_compiler.names)
        
        # 2. Push argument names as a constant tuple (must be hashable)
        arg_names = tuple(arg.arg for arg in node.args.args)
        
        # Record label for viewer
        full_func_name = ".".join(self.namespace_stack + [node.name])
        self.labels[full_func_name] = len(self.code)
        
        self.code.append('PUSH_CONST')
        self.code.append(self.get_const(arg_names))
        
        # 3. Push the compiled bytecode
        self.code.append('PUSH_CONST')
        self.code.append(self.get_const(func_bytecode))
        
        # 4. Create function object
        self.code.append('MAKE_FUNCTION')
        self.code.append(self.get_name(node.name))
        self.code.append(len(arg_names))
        
        # 5. Store function in a name
        self.code.append('STORE_NAME')
        self.code.append(self.get_name(node.name))

    def visit_Return(self, node):
        if node.value:
            self.visit(node.value)
        else:
            self.code.append('PUSH_CONST')
            self.code.append(self.get_const(None))
        self.code.append('RETURN_VALUE')

    def visit_Name(self, node):
        if isinstance(node.ctx, ast.Store):
            self.code.append('STORE_NAME')
        else:
            self.code.append('LOAD_NAME')
        self.code.append(self.get_name(node.id))

    def visit_Attribute(self, node):
        if isinstance(node.ctx, ast.Store):
            self.visit(node.value)
            self.code.append('STORE_ATTR')
            self.code.append(self.get_name(node.attr))
        else:
            self.visit(node.value)
            self.code.append('LOAD_ATTR')
            self.code.append(self.get_name(node.attr))

    def visit_UnaryOp(self, node):
        self.visit(node.operand)
        if isinstance(node.op, ast.Not):
            self.code.append('UNARY_NOT')
        elif isinstance(node.op, ast.USub):
            self.code.append('PUSH_CONST')
            self.code.append(self.get_const(-1))
            self.code.append('BINARY_OP')
            self.code.append('*')
        else:
            raise Exception(f"Unsupported unary operator: {type(node.op)}")

    def visit_Constant(self, node):
        self.code.append('PUSH_CONST')
        self.code.append(self.get_const(node.value))

    def visit_BinOp(self, node):
        self.visit(node.left)
        self.visit(node.right)
        op_map = {
            ast.Add: '+', ast.Sub: '-', ast.Mult: '*', ast.Div: '/', 
            ast.Mod: '%', ast.Pow: '**', ast.FloorDiv: '//',
            ast.BitOr: '|', ast.BitAnd: '&', ast.BitXor: '^',
            ast.LShift: '<<', ast.RShift: '>>'
        }
        self.code.append('BINARY_OP')
        self.code.append(op_map[type(node.op)])

    def visit_Compare(self, node):
        self.visit(node.left)
        for op, right in zip(node.ops, node.comparators):
            self.visit(right)
            op_map = {
                ast.Eq: '==', ast.NotEq: '!=', ast.Lt: '<', 
                ast.LtE: '<=', ast.Gt: '>', ast.GtE: '>=', ast.In: 'in'
            }
            self.code.append('BINARY_OP')
            self.code.append(op_map[type(op)])

    def visit_If(self, node):
        self.visit(node.test)
        self.code.append('POP_JUMP_IF_FALSE')
        jump_to_else = len(self.code)
        self.code.append(0) # placeholder

        for stmt in node.body:
            self.visit(stmt)
        
        if node.orelse:
            self.code.append('JUMP_ABSOLUTE')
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
        self.code.append('JUMP_ABSOLUTE')
        jump_to_end_idx = len(self.code)
        self.code.append(0) # placeholder
        
        # 4. Handler starts here
        self.code[handler_pos_idx] = len(self.code)
        
        # In our simple VM, the exception object is pushed to the stack
        # For each handler (except: ...), we should check if it matches the exception type
        # For now, let's just handle the first except block
        if node.handlers:
            handler = node.handlers[0]
            if handler.name: # except Exception as e
                self.code.append('STORE_NAME')
                self.code.append(self.get_name(handler.name))
            else:
                self.code.append('POP_TOP') # discard exception if not named
                
            for stmt in handler.body:
                self.visit(stmt)
        
        # 5. End of try/except
        self.code[jump_to_end_idx] = len(self.code)

    def visit_Raise(self, node):
        if node.exc:
            self.visit(node.exc)
        else:
            # Re-raise not supported yet in this simple VM
            self.code.append('PUSH_CONST')
            self.code.append(self.get_const(Exception("Exception raised")))
        self.code.append('RAISE_EXCEPTION')

    def visit_Dict(self, node):
        for key, val in zip(node.keys, node.values):
            self.visit(key)
            self.visit(val)
        self.code.append('BUILD_MAP')
        self.code.append(len(node.keys))

    def visit_Subscript(self, node):
        if isinstance(node.ctx, ast.Store):
            # For obj[idx] = val, the order should be val, obj, idx
            # But visit_Assign visits value first, then targets.
            # So val is already on stack.
            self.visit(node.value)
            self.visit(node.slice)
            self.code.append('STORE_SUBSCR')
        else:
            self.visit(node.value)
            self.visit(node.slice)
            self.code.append('BINARY_SUBSCR')

    def visit_While(self, node):
        start_pos = len(self.code)
        self.visit(node.test)
        
        self.code.append('POP_JUMP_IF_FALSE')
        jump_idx = len(self.code)
        self.code.append(0) # placeholder

        for stmt in node.body:
            self.visit(stmt)
            
        self.code.append('JUMP_ABSOLUTE')
        self.code.append(start_pos)
        
        self.code[jump_idx] = len(self.code)

    def visit_For(self, node):
        self.visit(node.iter)
        self.code.append('GET_ITER')
        
        start_pos = len(self.code)
        self.code.append('FOR_ITER')
        jump_idx = len(self.code)
        self.code.append(0) # placeholder
        
        # Assign target
        if isinstance(node.target, ast.Name):
            self.code.append('STORE_NAME')
            self.code.append(self.get_name(node.target.id))
        
        for stmt in node.body:
            self.visit(stmt)
            
        self.code.append('JUMP_ABSOLUTE')
        self.code.append(start_pos)
        
        self.code[jump_idx] = len(self.code)

    def visit_ClassDef(self, node):
        # Handle namespaces (which are pre-processed to classes)
        if self.used_names is not None:
            full_name = ".".join(self.namespace_stack + [node.name])
            if self.used_names.get(node.name, 0) == 0 and self.used_names.get(full_name, 0) == 0:
                return

        # 1. Build namespace object
        self.code.append('BUILD_NAMESPACE')
        self.code.append(self.get_name(node.name))
        
        # 2. Enter namespace
        self.code.append('ENTER_NAMESPACE')
        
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
                    module_source = f.read()
                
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
                self.code.append('BUILD_NAMESPACE')
                self.code.append(self.get_name(module_name))
                
                # 2. Enter namespace
                self.code.append('ENTER_NAMESPACE')
                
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
            else:
                raise ImportError(f"Fast module '{module_name}' not found. Use 'pyimport' for Python modules.")

    def visit_Global(self, node):
        for name in node.names:
            self.code.append('MARK_GLOBAL')
            self.code.append(self.get_name(name))

    def compile(self, source, optimize=True):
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
        self.code.append('RETURN_VALUE')
        
        # 4. Peephole Optimization
        if optimize:
            self.code = PeepholeOptimizer.optimize(self.code)
        
        metadata = {
            "version": "0.3.1",
            "compilation_time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "included_files": list(self.included_files),
            "compilation_path": os.getcwd(),
            "labels": self.labels
        }
        
        return Bytecode(self.code, self.constants, self.names, metadata=metadata)

def compile_dsl(source):
    # Call the class-based compiler to maintain consistency
    return Compiler().compile(source)
