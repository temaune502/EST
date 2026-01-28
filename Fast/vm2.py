import operator
import pickle

class VMError(Exception):
    pass

class FastExit(Exception):
    pass

class Bytecode:
    def __init__(self, code, constants, names, metadata=None):
        self.code = code
        self.constants = constants
        self.names = names
        self.metadata = metadata or {
            "version": "0.4.0-reg",
            "compilation_time": None,
            "included_files": [],
            "compilation_path": None,
            "labels": {}
        }

    def save(self, filename):
        with open(filename, 'wb') as f:
            pickle.dump(self, f)

    @staticmethod
    def load(filename):
        with open(filename, 'rb') as f:
            return pickle.load(f)

class DSLFunction:
    def __init__(self, bytecode, name, arg_names, vm, namespace=None, closure=None):
        self.bytecode = bytecode
        self.name = name
        self.arg_names = arg_names
        self.vm = vm
        self.namespace = namespace
        self.closure = closure or {}

    def __call__(self, *args):
        func_locals = self.vm.globals.copy()
        func_locals.update(self.closure)
        
        # In Register VM, we'll need to decide how to pass args.
        # For now, let's keep them in locals for LOAD_NAME to find.
        for name, val in zip(self.arg_names, args):
            func_locals[name] = val
        
        sub_vm = VM(self.vm.globals, func_locals)
        sub_vm.current_namespace = self.namespace
        sub_vm.global_names = self.vm.global_names.copy()
        return sub_vm.run(self.bytecode)

class Namespace:
    def __init__(self, name, parent=None):
        object.__setattr__(self, '__dict__', {})
        object.__setattr__(self, '__name__', name)
        object.__setattr__(self, '__parent__', parent)

    def __getattr__(self, item):
        if item in self.__dict__:
            return self.__dict__[item]
        raise AttributeError(f"Namespace '{self.__name__}' has no attribute '{item}'")
    
    def __setattr__(self, key, value):
        self.__dict__[key] = value

    def __call__(self, *args, **kwargs):
        # Simple instantiation: return a new namespace
        return Namespace(self.__name__ + "()", parent=self)

class VM:
    def __init__(self, globals_env=None, locals_dict=None):
        self.registers = [None] * 256 # Fixed size register file for simplicity
        self.block_stack = [] 
        self.globals = globals_env if globals_env is not None else {}
        self.locals = locals_dict if locals_dict is not None else {}
        self.current_namespace = None
        self.ns_stack = []
        self.global_names = set()
        self.is_namespace_scope = False

    def run(self, bytecode):
        self.bytecode = bytecode
        pc = 0
        code = bytecode.code
        constants = bytecode.constants
        names = bytecode.names
        
        # Ensure registers are large enough for this bytecode
        # Scanning bytecode for max register index:
        INSTR_REG_ARGS = {
            'LOAD_CONST': [0], 'LOAD_NAME': [0], 'STORE_NAME': [1],
            'LOAD_ATTR': [0, 1], 'STORE_ATTR': [0, 2], 'LOAD_GLOBAL': [0], 'STORE_GLOBAL': [1],
            'BIN_OP': [0, 1, 2], 'UNARY_OP': [0, 1], 'CALL': [0, 1], 'RETURN': [0],
            'JUMP': [], 'JUMP_IF_FALSE': [0], 'JUMP_IF_TRUE': [0],
            'GET_ITER': [0, 1], 'FOR_ITER': [0, 1], 'BUILD_LIST': [0, 1], 'BUILD_MAP': [0, 1],
            'MOVE': [0, 1], 'SETUP_EXCEPT': [], 'POP_BLOCK': [], 'FETCH_EXCEPTION': [0],
            'RAISE_EXCEPTION': [0], 'MAKE_FUNCTION': [0, 2, 3], 'BUILD_NAMESPACE': [0],
            'ENTER_NAMESPACE': [0], 'EXIT_NAMESPACE': [], 'MARK_GLOBAL': [],
            'CHECK_TYPE': [0], 'IS_INSTANCE': [0, 1], 'UNPACK_SEQUENCE': [0, 1], 
            'BINARY_SUBSCR': [0, 1, 2], 'STORE_SUBSCR': [0, 1, 2],
            'DELETE_NAME': [], 'DELETE_SUBSCR': [0, 1], 'DELETE_ATTR': [0]
        }
        
        # We need INSTR_ARGS for skipping. Let's define it here to avoid circular import issues
        # or relying on PeepholeOptimizer internal structure.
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

        max_reg = len(self.registers) - 1
        i = 0
        while i < len(code):
            instr = code[i]
            if instr in INSTR_REG_ARGS:
                reg_indices = INSTR_REG_ARGS[instr]
                for rel_pos in reg_indices:
                    reg_val = code[i + 1 + rel_pos]
                    if reg_val > max_reg: max_reg = reg_val
                
                # Advance i by arg count
                i += 1 + INSTR_ARGS.get(instr, 0)
            else:
                i += 1
        
        # Also check for ranges (BUILD_LIST, UNPACK_SEQUENCE, etc.)
        i = 0
        while i < len(code):
            instr = code[i]
            if instr == 'BUILD_LIST':
                start = code[i+2]
                count = code[i+3]
                if start + count - 1 > max_reg: max_reg = start + count - 1
            elif instr == 'UNPACK_SEQUENCE':
                start = code[i+2]
                count = code[i+3]
                if start + count - 1 > max_reg: max_reg = start + count - 1
            elif instr == 'CALL':
                func_reg = code[i+2]
                argc = code[i+3]
                if func_reg + argc > max_reg: max_reg = func_reg + argc
            
            i += 1 + INSTR_ARGS.get(instr, 0)

        if max_reg >= len(self.registers):
            self.registers.extend([None] * (max_reg - len(self.registers) + 1))

        while pc < len(code):
            try:
                instr = code[pc]
                pc += 1
                
                if instr == 'LOAD_CONST':
                    dst = code[pc]
                    const_idx = code[pc+1]
                    pc += 2
                    self.registers[dst] = constants[const_idx]
                    
                elif instr == 'LOAD_NAME':
                    dst = code[pc]
                    name_idx = code[pc+1]
                    pc += 2
                    name = names[name_idx]
                    
                    if name in self.locals:
                        self.registers[dst] = self.locals[name]
                    else:
                        found = False
                        curr = self.current_namespace
                        while curr:
                            if name in curr.__dict__:
                                self.registers[dst] = curr.__dict__[name]
                                found = True
                                break
                            curr = curr.__parent__
                        
                        if not found:
                            if name in self.globals:
                                self.registers[dst] = self.globals[name]
                            elif name in __builtins__:
                                self.registers[dst] = __builtins__[name]
                            else:
                                raise VMError(f"Name '{name}' is not defined")

                elif instr == 'STORE_NAME':
                    name_idx = code[pc]
                    src = code[pc+1]
                    pc += 2
                    name = names[name_idx]
                    val = self.registers[src]
                    
                    if self.is_namespace_scope and self.current_namespace:
                        setattr(self.current_namespace, name, val)
                    elif name in self.global_names:
                        self.globals[name] = val
                    else:
                        self.locals[name] = val
                        if self.locals is self.globals:
                            self.globals[name] = val

                elif instr == 'DELETE_NAME':
                    name_idx = code[pc]
                    pc += 1
                    name = names[name_idx]
                    if name in self.locals:
                        del self.locals[name]
                    elif name in self.globals:
                        del self.globals[name]
                    else:
                        raise VMError(f"Name '{name}' is not defined")

                elif instr == 'DELETE_SUBSCR':
                    obj_reg = code[pc]
                    idx_reg = code[pc+1]
                    pc += 2
                    del self.registers[obj_reg][self.registers[idx_reg]]

                elif instr == 'DELETE_ATTR':
                    obj_reg = code[pc]
                    name_idx = code[pc+1]
                    pc += 2
                    delattr(self.registers[obj_reg], names[name_idx])

                elif instr == 'BIN_OP':
                    dst = code[pc]
                    src1 = code[pc+1]
                    src2 = code[pc+2]
                    op = code[pc+3]
                    pc += 4
                    
                    a = self.registers[src1]
                    b = self.registers[src2]
                    
                    if op == '+': self.registers[dst] = a + b
                    elif op == '-': self.registers[dst] = a - b
                    elif op == '*': self.registers[dst] = a * b
                    elif op == '/': self.registers[dst] = a / b
                    elif op == '==': self.registers[dst] = a == b
                    elif op == '<': self.registers[dst] = a < b
                    elif op == '>': self.registers[dst] = a > b
                    elif op == '<=': self.registers[dst] = a <= b
                    elif op == '>=': self.registers[dst] = a >= b
                    elif op == '!=': self.registers[dst] = a != b
                    elif op == 'in': self.registers[dst] = a in b
                    elif op == '%': self.registers[dst] = a % b
                    elif op == '**': self.registers[dst] = a ** b
                    elif op == '//': self.registers[dst] = a // b
                    elif op == '|': self.registers[dst] = a | b
                    elif op == '&': self.registers[dst] = a & b
                    elif op == '^': self.registers[dst] = a ^ b
                    elif op == '<<': self.registers[dst] = a << b
                    elif op == '>>': self.registers[dst] = a >> b
                    # ... add others as needed
                    else: raise VMError(f"Unknown operator {op}")

                elif instr == 'CALL':
                    dst = code[pc]
                    func_reg = code[pc+1]
                    argc = code[pc+2]
                    pc += 3
                    
                    # Args are expected to be in consecutive registers starting from func_reg + 1
                    args = [self.registers[func_reg + 1 + i] for i in range(argc)]
                    func = self.registers[func_reg]
                    self.registers[dst] = func(*args)

                elif instr == 'JUMP':
                    target = code[pc]
                    pc = target

                elif instr == 'JUMP_IF_FALSE':
                    src = code[pc]
                    target = code[pc+1]
                    pc += 2
                    if not self.registers[src]:
                        pc = target

                elif instr == 'JUMP_IF_TRUE':
                    src = code[pc]
                    target = code[pc+1]
                    pc += 2
                    if self.registers[src]:
                        pc = target

                elif instr == 'RETURN':
                    src = code[pc]
                    pc += 1
                    return self.registers[src]

                elif instr == 'MOVE':
                    dst = code[pc]
                    src = code[pc+1]
                    pc += 2
                    self.registers[dst] = self.registers[src]

                elif instr == 'UNARY_OP':
                    dst = code[pc]
                    src = code[pc+1]
                    op = code[pc+2]
                    pc += 3
                    
                    val = self.registers[src]
                    if op == '+': self.registers[dst] = +val
                    elif op == '-': self.registers[dst] = -val
                    elif op == 'not': self.registers[dst] = not val
                    elif op == '~': self.registers[dst] = ~val
                    else: raise VMError(f"Unknown unary operator {op}")

                elif instr == 'LOAD_ATTR':
                    dst = code[pc]
                    obj_reg = code[pc+1]
                    name_idx = code[pc+2]
                    pc += 3
                    obj = self.registers[obj_reg]
                    name = names[name_idx]
                    self.registers[dst] = getattr(obj, name)

                elif instr == 'STORE_ATTR':
                    obj_reg = code[pc]
                    name_idx = code[pc+1]
                    src = code[pc+2]
                    pc += 3
                    obj = self.registers[obj_reg]
                    name = names[name_idx]
                    val = self.registers[src]
                    setattr(obj, name, val)

                elif instr == 'BUILD_LIST':
                    dst = code[pc]
                    start_reg = code[pc+1]
                    count = code[pc+2]
                    pc += 3
                    self.registers[dst] = self.registers[start_reg : start_reg + count]

                elif instr == 'BUILD_MAP':
                    dst = code[pc]
                    start_reg = code[pc+1]
                    count = code[pc+2]
                    pc += 3
                    items = {}
                    for i in range(count):
                        key = self.registers[start_reg + i*2]
                        val = self.registers[start_reg + i*2 + 1]
                        items[key] = val
                    self.registers[dst] = items

                elif instr == 'BINARY_SUBSCR':
                    dst = code[pc]
                    obj_reg = code[pc+1]
                    idx_reg = code[pc+2]
                    pc += 3
                    self.registers[dst] = self.registers[obj_reg][self.registers[idx_reg]]

                elif instr == 'STORE_SUBSCR':
                    obj_reg = code[pc]
                    idx_reg = code[pc+1]
                    src_reg = code[pc+2]
                    pc += 3
                    self.registers[obj_reg][self.registers[idx_reg]] = self.registers[src_reg]

                elif instr == 'UNPACK_SEQUENCE':
                    src_reg = code[pc]
                    start_dst = code[pc+1]
                    count = code[pc+2]
                    pc += 3
                    seq = self.registers[src_reg]
                    for i, val in enumerate(seq):
                        if i >= count: break
                        self.registers[start_dst + i] = val

                elif instr == 'MAKE_FUNCTION':
                    dst = code[pc]
                    name_idx = code[pc+1]
                    arg_names_reg = code[pc+2]
                    bc_reg = code[pc+3]
                    pc += 4
                    
                    func_name = names[name_idx]
                    arg_names = self.registers[arg_names_reg]
                    func_bytecode = self.registers[bc_reg]
                    
                    closure = self.locals.copy()
                    dsl_func = DSLFunction(func_bytecode, func_name, arg_names, self,
                                          namespace=self.current_namespace,
                                          closure=closure)
                    self.registers[dst] = dsl_func
                    
                    if self.locals is self.globals:
                        self.locals[func_name] = dsl_func
                        self.globals[func_name] = dsl_func

                elif instr == 'GET_ITER':
                    dst = code[pc]
                    src = code[pc+1]
                    pc += 2
                    self.registers[dst] = iter(self.registers[src])

                elif instr == 'FOR_ITER':
                    dst = code[pc]
                    iter_reg = code[pc+1]
                    target = code[pc+2]
                    pc += 3
                    try:
                        self.registers[dst] = next(self.registers[iter_reg])
                    except StopIteration:
                        pc = target

                elif instr == 'SETUP_EXCEPT':
                    handler_pc = code[pc]
                    pc += 1
                    self.block_stack.append(('except', handler_pc))

                elif instr == 'POP_BLOCK':
                    self.block_stack.pop()

                elif instr == 'FETCH_EXCEPTION':
                    dst = code[pc]
                    pc += 1
                    self.registers[dst] = getattr(self, 'last_exception', None)

                elif instr == 'RAISE_EXCEPTION':
                    src = code[pc]
                    pc += 1
                    raise self.registers[src]

                elif instr == 'BUILD_NAMESPACE':
                    dst = code[pc]
                    name_idx = code[pc+1]
                    pc += 2
                    name = names[name_idx]
                    self.registers[dst] = Namespace(name, parent=self.current_namespace)

                elif instr == 'ENTER_NAMESPACE':
                    ns_reg = code[pc]
                    pc += 1
                    ns = self.registers[ns_reg]
                    self.ns_stack.append(self.current_namespace)
                    self.current_namespace = ns
                    self.is_namespace_scope = True

                elif instr == 'EXIT_NAMESPACE':
                    self.current_namespace = self.ns_stack.pop()
                    self.is_namespace_scope = len(self.ns_stack) > 0

                elif instr == 'MARK_GLOBAL':
                    name_idx = code[pc]
                    pc += 1
                    self.global_names.add(names[name_idx])

                elif instr == 'CHECK_TYPE':
                    src = code[pc]
                    type_name_idx = code[pc+1]
                    pc += 2
                    val = self.registers[src]
                    type_name = names[type_name_idx]
                    
                    # Resolve type from environment
                    expected_type = None
                    if type_name in self.locals:
                        expected_type = self.locals[type_name]
                    elif type_name in self.globals:
                        expected_type = self.globals[type_name]
                    elif type_name in __builtins__:
                        expected_type = __builtins__[type_name]
                    
                    if expected_type and not isinstance(val, expected_type):
                        raise TypeError(f"Expected {type_name}, got {type(val).__name__}")

                elif instr == 'IS_INSTANCE':
                    dst = code[pc]
                    src = code[pc+1]
                    type_name_idx = code[pc+2]
                    pc += 3
                    val = self.registers[src]
                    type_name = names[type_name_idx]
                    
                    expected_type = None
                    if type_name in self.locals:
                        expected_type = self.locals[type_name]
                    elif type_name in self.globals:
                        expected_type = self.globals[type_name]
                    elif type_name in __builtins__:
                        expected_type = __builtins__[type_name]
                    
                    self.registers[dst] = isinstance(val, expected_type) if expected_type else False

                elif instr == 'UNPACK_SEQUENCE':
                    src_reg = code[pc]
                    start_dst_reg = code[pc+1]
                    count = code[pc+2]
                    pc += 3
                    seq = self.registers[src_reg]
                    for i in range(count):
                        self.registers[start_dst_reg + i] = seq[i]
                
                else:
                    raise VMError(f"Unknown instruction: {instr}")

            except Exception as e:
                if isinstance(e, FastExit): raise e
                
                if self.block_stack:
                    b_type, handler_pc = self.block_stack.pop()
                    if b_type == 'except':
                        self.last_exception = e
                        pc = handler_pc
                        continue
                raise e

        return None
