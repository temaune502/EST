import sys
import os
import pickle
from vm2 import Bytecode

def disassemble(bc, depth=0, name="Main"):
    indent = "  " * depth
    print(f"{indent}--- Scope: {name} ---")
    
    # Tables for current scope
    print(f"{indent}Constants Table:")
    for idx, c in enumerate(bc.constants):
        if isinstance(c, Bytecode):
            print(f"{indent}  [{idx}]: <Nested Bytecode Object>")
        else:
            print(f"{indent}  [{idx}]: {repr(c)}")
    
    print(f"{indent}Names Table:")
    for idx, n in enumerate(bc.names):
        print(f"{indent}  [{idx}]: {n}")
    print()

    code = bc.code
    i = 0
    labels = {}
    if hasattr(bc, 'metadata') and bc.metadata:
        labels = {v: k for k, v in bc.metadata.get('labels', {}).items()}

    while i < len(code):
        addr = i
        if addr in labels:
            print(f"{indent}  [{labels[addr]}:]")

        instr = code[i]
        i += 1
        
        args = []
        
        # New Register-based decoding
        if instr == 'LOAD_CONST':
            dst = code[i]
            idx = code[i+1]
            i += 2
            val = bc.constants[idx]
            args = [f"R{dst}", f"idx:{idx} ({repr(val)})"]
        elif instr == 'LOAD_NAME':
            dst = code[i]
            idx = code[i+1]
            i += 2
            args = [f"R{dst}", f"idx:{idx} ({bc.names[idx]})"]
        elif instr == 'STORE_NAME':
            idx = code[i]
            src = code[i+1]
            i += 2
            args = [f"idx:{idx} ({bc.names[idx]})", f"R{src}"]
        elif instr == 'DELETE_NAME':
            idx = code[i]
            i += 1
            args = [f"idx:{idx} ({bc.names[idx]})"]
        elif instr == 'DELETE_SUBSCR':
            obj = code[i]
            idx = code[i+1]
            i += 2
            args = [f"R{obj}", f"R{idx}"]
        elif instr == 'DELETE_ATTR':
            obj = code[i]
            idx = code[i+1]
            i += 2
            args = [f"R{obj}", f"idx:{idx} ({bc.names[idx]})"]
        elif instr == 'BIN_OP':
            dst = code[i]
            s1 = code[i+1]
            s2 = code[i+2]
            op = code[i+3]
            i += 4
            args = [f"R{dst}", f"R{s1}", f"R{s2}", f"'{op}'"]
        elif instr == 'CALL':
            dst = code[i]
            func = code[i+1]
            argc = code[i+2]
            i += 3
            args = [f"R{dst}", f"R{func}", f"argc:{argc}"]
        elif instr == 'JUMP':
            target = code[i]
            i += 1
            args = [f"target:{target}"]
        elif instr == 'JUMP_IF_FALSE':
            src = code[i]
            target = code[i+1]
            i += 2
            args = [f"R{src}", f"target:{target}"]
        elif instr == 'JUMP_IF_TRUE':
            src = code[i]
            target = code[i+1]
            i += 2
            args = [f"R{src}", f"target:{target}"]
        elif instr == 'RETURN':
            src = code[i]
            i += 1
            args = [f"R{src}"]
        elif instr == 'MOVE':
            dst = code[i]
            src = code[i+1]
            i += 2
            args = [f"R{dst}", f"R{src}"]
        elif instr == 'UNARY_OP':
            dst = code[i]
            src = code[i+1]
            op = code[i+2]
            i += 3
            args = [f"R{dst}", f"R{src}", f"'{op}'"]
        elif instr == 'LOAD_ATTR':
            dst = code[i]
            obj = code[i+1]
            idx = code[i+2]
            i += 3
            args = [f"R{dst}", f"R{obj}", f"idx:{idx} ({bc.names[idx]})"]
        elif instr == 'STORE_ATTR':
            obj = code[i]
            idx = code[i+1]
            src = code[i+2]
            i += 3
            args = [f"R{obj}", f"idx:{idx} ({bc.names[idx]})", f"R{src}"]
        elif instr == 'BUILD_LIST':
            dst = code[i]
            start = code[i+1]
            count = code[i+2]
            i += 3
            args = [f"R{dst}", f"R{start}...R{start+count-1}", f"count:{count}"]
        elif instr == 'BUILD_MAP':
            dst = code[i]
            start = code[i+1]
            count = code[i+2]
            i += 3
            args = [f"R{dst}", f"R{start}...R{start+count*2-1}", f"pairs:{count}"]
        elif instr == 'BINARY_SUBSCR':
            dst = code[i]
            obj = code[i+1]
            idx = code[i+2]
            i += 3
            args = [f"R{dst}", f"R{obj}", f"R{idx}"]
        elif instr == 'STORE_SUBSCR':
            obj = code[i]
            idx = code[i+1]
            src = code[i+2]
            i += 3
            args = [f"R{obj}", f"R{idx}", f"R{src}"]
        elif instr == 'MAKE_FUNCTION':
            dst = code[i]
            idx = code[i+1]
            arg_names_reg = code[i+2]
            bc_reg = code[i+3]
            i += 4
            args = [f"R{dst}", f"idx:{idx} ({bc.names[idx]})", f"args:R{arg_names_reg}", f"bc:R{bc_reg}"]
        elif instr == 'GET_ITER':
            dst = code[i]
            src = code[i+1]
            i += 2
            args = [f"R{dst}", f"R{src}"]
        elif instr == 'FOR_ITER':
            dst = code[i]
            iter_reg = code[i+1]
            target = code[i+2]
            i += 3
            args = [f"R{dst}", f"R{iter_reg}", f"target:{target}"]
        elif instr == 'SETUP_EXCEPT':
            target = code[i]
            i += 1
            args = [f"target:{target}"]
        elif instr == 'POP_BLOCK':
            pass
        elif instr == 'FETCH_EXCEPTION':
            dst = code[i]
            i += 1
            args = [f"R{dst}"]
        elif instr == 'RAISE_EXCEPTION':
            src = code[i]
            i += 1
            args = [f"R{src}"]
        elif instr == 'BUILD_NAMESPACE':
            dst = code[i]
            idx = code[i+1]
            i += 2
            args = [f"R{dst}", f"idx:{idx} ({bc.names[idx]})"]
        elif instr == 'ENTER_NAMESPACE':
            src = code[i]
            i += 1
            args = [f"R{src}"]
        elif instr == 'EXIT_NAMESPACE':
            pass
        elif instr == 'MARK_GLOBAL':
            idx = code[i]
            i += 1
            args = [f"idx:{idx} ({bc.names[idx]})"]
        elif instr == 'CHECK_TYPE':
            src = code[i]
            idx = code[i+1]
            i += 2
            args = [f"R{src}", f"idx:{idx} ({bc.names[idx]})"]
        elif instr == 'IS_INSTANCE':
            dst = code[i]
            src = code[i+1]
            idx = code[i+2]
            i += 3
            args = [f"R{dst}", f"R{src}", f"idx:{idx} ({bc.names[idx]})"]
        elif instr == 'UNPACK_SEQUENCE':
            src = code[i]
            start = code[i+1]
            count = code[i+2]
            i += 3
            args = [f"R{src}", f"R{start}...R{start+count-1}", f"count:{count}"]
        else:
            # Handle unknown or legacy instructions (like PUSH_CONST/POP_TOP if they appear)
            if instr in ('PUSH_CONST', 'POP_TOP'):
                pass # Or add minimal decoding
        
        arg_str = ", ".join(args)
        print(f"{indent}  {addr:04}  {instr:<20} {arg_str}")

    # Now, find all Bytecode objects in constants and display them
    for idx, c in enumerate(bc.constants):
        if isinstance(c, Bytecode):
            print()
            disassemble(c, depth + 1, f"Nested Func (const[{idx}])")

def main():
    if len(sys.argv) < 2:
        print("Usage: python fast_dis.py <file.fastc>")
        return

    file_path = sys.argv[1]
    if not os.path.exists(file_path):
        print(f"Error: File {file_path} not found.")
        return

    try:
        with open(file_path, 'rb') as f:
            bytecode = pickle.load(f)
        
        print(f"Disassembling {file_path}...")
        if hasattr(bytecode, 'metadata') and bytecode.metadata:
            print("Metadata:")
            for k, v in bytecode.metadata.items():
                if k != 'labels': # Labels are shown inline
                    print(f"  {k}: {v}")
        print("-" * 50)
        disassemble(bytecode)
        
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
