import operator
import pickle

class VMError(Exception):
    pass

class FastExit(Exception):
    """Виключення для переривання виконання конкретного рантайму."""
    pass

class Bytecode:
    def __init__(self, code, constants, names, metadata=None):
        self.code = code
        self.constants = constants
        self.names = names
        self.metadata = metadata or {
            "version": "0.3.1",
            "compilation_time": None,
            "included_files": [],
            "compilation_path": None,
            "labels": {} # Function names -> PC map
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
        # Create a new scope for the function
        # Start with global environment, then add closure, then arguments
        func_locals = self.vm.globals.copy()
        func_locals.update(self.closure)
        
        for name, val in zip(self.arg_names, args):
            func_locals[name] = val
        
        # Run in a new VM instance with the shared constants and names
        # but separate stack and locals
        sub_vm = VM(self.vm.globals, func_locals)
        sub_vm.current_namespace = self.namespace
        # Sync global names set
        sub_vm.global_names = self.vm.global_names.copy()
        return sub_vm.run(self.bytecode)

class Namespace:
    def __init__(self, name, parent=None):
        object.__setattr__(self, '__dict__', {})
        object.__setattr__(self, '__name__', name)
        object.__setattr__(self, '__parent__', parent)

    def __repr__(self):
        return f"<Namespace {self.__name__}>"

    def __getattr__(self, item):
        if item in self.__dict__:
            return self.__dict__[item]
        raise AttributeError(f"Namespace '{self.__name__}' has no attribute '{item}'")
    
    def __setattr__(self, key, value):
        self.__dict__[key] = value

class VM:
    def __init__(self, globals_env=None, locals_dict=None):
        self.stack = []
        self.block_stack = [] # Stack of (type, handler_pc, stack_depth)
        self.globals = globals_env if globals_env is not None else {}
        self.locals = locals_dict if locals_dict is not None else {}
        self.current_namespace = None
        self.ns_stack = [] # Stack for nested namespaces
        self.global_names = set() # Names marked as global in the current scope
        self.is_namespace_scope = False # Whether STORE_NAME should go to current_namespace
        # Keep track of functions to persist them in the environment
        self._sync_env_on_exit = True

    def run(self, bytecode):
        self.bytecode = bytecode # Store current bytecode for introspection
        pc = 0
        code = bytecode.code
        constants = bytecode.constants
        names = bytecode.names
        
        while pc < len(code):
            try:
                instr = code[pc]
                pc += 1
                
                if instr == 'PUSH_CONST':
                    idx = code[pc]
                    pc += 1
                    self.stack.append(constants[idx])
                    
                elif instr == 'LOAD_NAME':
                    idx = code[pc]
                    pc += 1
                    name = names[idx]
                    # Resolution order: locals -> namespace hierarchy -> globals -> builtins
                    if name in self.locals:
                        self.stack.append(self.locals[name])
                    else:
                        # Search in current namespace and its parents
                        found = False
                        curr = self.current_namespace
                        while curr:
                            if name in curr.__dict__:
                                self.stack.append(curr.__dict__[name])
                                found = True
                                break
                            curr = curr.__parent__
                        
                        if not found:
                            if name in self.globals:
                                self.stack.append(self.globals[name])
                            elif name in __builtins__:
                                self.stack.append(__builtins__[name])
                            else:
                                raise VMError(f"Name '{name}' is not defined")
                        
                elif instr == 'STORE_NAME':
                    idx = code[pc]
                    pc += 1
                    name = names[idx]
                    val = self.stack.pop()
                    if self.is_namespace_scope and self.current_namespace:
                        setattr(self.current_namespace, name, val)
                    elif name in self.global_names:
                        self.globals[name] = val
                    else:
                        self.locals[name] = val
                        # Update globals if we are in top-level scope to persist changes
                        if self.locals is self.globals:
                            self.globals[name] = val

                elif instr == 'DUP_TOP':
                    self.stack.append(self.stack[-1])

                elif instr == 'UNPACK_SEQUENCE':
                    count = code[pc]
                    pc += 1
                    items = self.stack.pop()
                    # Convert to list if it's not already (e.g. tuple or range)
                    if not hasattr(items, '__len__'):
                        items = list(items)
                    if len(items) != count:
                        raise VMError(f"Expected {count} items to unpack, got {len(items)}")
                    # Push items in reverse order
                    for i in range(count - 1, -1, -1):
                        self.stack.append(items[i])
                
                elif instr == 'CALL_FUNCTION':
                    argc = code[pc]
                    pc += 1
                    args = [self.stack.pop() for _ in range(argc)]
                    args.reverse()
                    func = self.stack.pop()
                    result = func(*args)
                    self.stack.append(result)

                elif instr == 'CALL_FUNCTION_KW':
                    argc = code[pc]
                    pc += 1
                    kwargs = self.stack.pop()
                    args = [self.stack.pop() for _ in range(argc)]
                    args.reverse()
                    func = self.stack.pop()
                    result = func(*args, **kwargs)
                    self.stack.append(result)

                elif instr == 'MAKE_FUNCTION':
                    name_idx = code[pc]
                    pc += 1
                    arg_count = code[pc]
                    pc += 1
                    func_bytecode = self.stack.pop()
                    func_name = names[name_idx]
                    arg_names = self.stack.pop()
                    
                    # Capture current locals as closure for the function
                    closure = self.locals.copy()
                    dsl_func = DSLFunction(func_bytecode, func_name, arg_names, self, 
                                          namespace=self.current_namespace,
                                          closure=closure)
                    self.stack.append(dsl_func)
                    # Якщо ми на верхньому рівні, функція має потрапити в locals/globals
                    if self.locals is self.globals:
                        self.locals[func_name] = dsl_func
                        self.globals[func_name] = dsl_func

                elif instr == 'MARK_GLOBAL':
                    idx = code[pc]
                    pc += 1
                    name = names[idx]
                    self.global_names.add(name)

                elif instr == 'BUILD_NAMESPACE':
                    name_idx = code[pc]
                    pc += 1
                    ns_name = names[name_idx]
                    ns = Namespace(ns_name, parent=self.current_namespace)
                    self.stack.append(ns)

                elif instr == 'ENTER_NAMESPACE':
                    ns = self.stack.pop()
                    if self.current_namespace:
                        self.ns_stack.append((self.current_namespace, self.is_namespace_scope))
                    self.current_namespace = ns
                    self.is_namespace_scope = True
                    
                elif instr == 'EXIT_NAMESPACE':
                    ns = self.current_namespace
                    if self.ns_stack:
                        self.current_namespace, self.is_namespace_scope = self.ns_stack.pop()
                    else:
                        self.current_namespace = None
                        self.is_namespace_scope = False
                    self.stack.append(ns)
                    
                elif instr == 'LOAD_ATTR':
                    idx = code[pc]
                    pc += 1
                    attr_name = names[idx]
                    obj = self.stack.pop()
                    try:
                        self.stack.append(getattr(obj, attr_name))
                    except AttributeError as e:
                        raise VMError(str(e))

                elif instr == 'STORE_ATTR':
                    idx = code[pc]
                    pc += 1
                    attr_name = names[idx]
                    obj = self.stack.pop()
                    val = self.stack.pop()
                    setattr(obj, attr_name, val)

                elif instr == 'BINARY_OP':
                    op_name = code[pc]
                    pc += 1
                    b = self.stack.pop()
                    a = self.stack.pop()
                    if op_name == '+': self.stack.append(a + b)
                    elif op_name == '-': self.stack.append(a - b)
                    elif op_name == '*': self.stack.append(a * b)
                    elif op_name == '/': self.stack.append(a / b)
                    elif op_name == '//': self.stack.append(a // b)
                    elif op_name == '**': self.stack.append(a ** b)
                    elif op_name == '%': self.stack.append(a % b)
                    elif op_name == '==': self.stack.append(a == b)
                    elif op_name == '!=': self.stack.append(a != b)
                    elif op_name == '<': self.stack.append(a < b)
                    elif op_name == '<=': self.stack.append(a <= b)
                    elif op_name == '>': self.stack.append(a > b)
                    elif op_name == '>=': self.stack.append(a >= b)
                    elif op_name == 'in': self.stack.append(a in b)
                    elif op_name == '|': self.stack.append(a | b)
                    elif op_name == '&': self.stack.append(a & b)
                    elif op_name == '^': self.stack.append(a ^ b)
                    elif op_name == '<<': self.stack.append(a << b)
                    elif op_name == '>>': self.stack.append(a >> b)
                    else: raise VMError(f"Unknown operator {op_name}")

                elif instr == 'UNARY_NOT':
                    val = self.stack.pop()
                    self.stack.append(not val)

                elif instr == 'BUILD_LIST':
                    count = code[pc]
                    pc += 1
                    items = [self.stack.pop() for _ in range(count)]
                    items.reverse()
                    self.stack.append(items)

                elif instr == 'BUILD_MAP':
                    count = code[pc]
                    pc += 1
                    # In BUILD_MAP, the stack contains key-value pairs
                    # [key1, value1, key2, value2, ...]
                    # We pop them in reverse order
                    items = {}
                    for _ in range(count):
                        val = self.stack.pop()
                        key = self.stack.pop()
                        items[key] = val
                    self.stack.append(items)

                elif instr == 'BINARY_SUBSCR':
                    idx = self.stack.pop()
                    obj = self.stack.pop()
                    self.stack.append(obj[idx])

                elif instr == 'STORE_SUBSCR':
                    idx = self.stack.pop()
                    obj = self.stack.pop()
                    val = self.stack.pop()
                    obj[idx] = val

                elif instr == 'JUMP_ABSOLUTE':
                    target = code[pc]
                    pc = target

                elif instr == 'POP_JUMP_IF_FALSE':
                    target = code[pc]
                    pc += 1
                    val = self.stack.pop()
                    if not val:
                        pc = target

                elif instr == 'FOR_ITER':
                    jump_target = code[pc]
                    pc += 1
                    iter_obj = self.stack[-1]
                    try:
                        next_val = next(iter_obj)
                        self.stack.append(next_val)
                    except StopIteration:
                        self.stack.pop() # remove iterator
                        pc = jump_target

                elif instr == 'GET_ITER':
                    obj = self.stack.pop()
                    self.stack.append(iter(obj))

                elif instr == 'CHECK_TYPE':
                    type_name_idx = code[pc]
                    pc += 1
                    type_name = names[type_name_idx]
                    val = self.stack[-1] # Peak top of stack
                    
                    # Mapping of DSL type names to Python types
                    type_map = {
                        'int': int,
                        'str': str,
                        'float': float,
                        'bool': bool,
                        'list': list,
                        'dict': dict,
                        'any': object,
                        'None': type(None),
                        'null': type(None)
                    }
                    
                    if type_name in type_map:
                        expected_type = type_map[type_name]
                        if not isinstance(val, expected_type):
                            raise VMError(f"TypeError: Expected {type_name}, got {type(val).__name__}")
                    else:
                        # If it's not a primitive, it might be a namespace or a class
                        # For now, we just skip check if we don't know the type
                        pass
                    # Value stays on stack for STORE_NAME or other use
 
                elif instr == 'POP_TOP':
                    self.stack.pop()

                elif instr == 'SETUP_EXCEPT':
                    handler_pc = code[pc]
                    pc += 1
                    self.block_stack.append(('except', handler_pc, len(self.stack)))

                elif instr == 'POP_BLOCK':
                    self.block_stack.pop()

                elif instr == 'RAISE_EXCEPTION':
                    # Expects exception object on top of stack
                    exc = self.stack.pop()
                    raise exc if isinstance(exc, Exception) else Exception(str(exc))

                elif instr == 'RETURN_VALUE':
                    return self.stack.pop() if self.stack else None
                    
                else:
                    raise VMError(f"Unknown instruction: {instr}")
            
            except Exception as e:
                # FastExit не перехоплюється блоками except всередині DSL
                if isinstance(e, FastExit):
                    raise e
                
                # Check if we have an exception handler
                if self.block_stack:
                    b_type, handler_pc, stack_depth = self.block_stack.pop()
                    if b_type == 'except':
                        # Restore stack depth
                        while len(self.stack) > stack_depth:
                            self.stack.pop()
                        # Push exception object to stack
                        self.stack.append(e)
                        # Jump to handler
                        pc = handler_pc
                        continue
                # No handler, re-raise
                raise e

        return self.stack.pop() if self.stack else None

    def get_variables(self):
        """Returns all variables and functions in the current scope."""
        return self.locals.copy()

    def get_functions(self):
        """Returns only DSL functions defined in the current scope."""
        return {k: v for k, v in self.locals.items() if isinstance(v, DSLFunction)}

    def get_variable(self, name):
        """Returns a variable value by name."""
        if name in self.locals:
            return self.locals[name]
        if name in self.globals:
            return self.globals[name]
        return None
