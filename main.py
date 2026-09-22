import sys
import os

if __name__ == "__main__":
    os.makedirs("logs", exist_ok=True)
    from orchestrator import main
    main()
