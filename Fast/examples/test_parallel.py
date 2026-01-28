import time
import sys
from fast_runtime import FastManager

def test_parallel():
    manager = FastManager()
    
    # Код для першого рантайму, який завершується через terminate()
    code1 = """
log('RT1: Starting')
sleep(1)
log('RT1: About to terminate')
terminate(42)
log('RT1: This should not be shown')
"""

    # Код для другого рантайму, який працює довше
    code2 = """
log('RT2: Starting')
sleep(2)
log('RT2: Finished normally')
return 'Success'
"""

    print("Main: Starting parallel run...")
    results = manager.run_parallel({
        'Worker1': code1,
        'Worker2': code2
    })
    
    print(f"Main: All finished. Results: {results}")
    sys.stdout.flush()
    
    # Перевірка результатів
    assert results['Worker1'] == 42
    assert results['Worker2'] == 'Success'
    print("Main: Verification successful!")
    sys.stdout.flush()

if __name__ == "__main__":
    test_parallel()
