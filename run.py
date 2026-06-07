# run.py
import os
import sys
import subprocess

def main():
    print("=== AI-Augmented Hardware Test System: Startup Utility ===")
    
    # 1. Verify working directory is project root
    workspace_dir = os.path.dirname(os.path.abspath(__file__))
    os.chdir(workspace_dir)
    print(f"Working directory: {workspace_dir}")
    
    # 2. Check virtual environment
    venv_dir = os.path.join(workspace_dir, ".venv")
    python_exe = os.path.join(venv_dir, "Scripts", "python.exe")
    pip_exe = os.path.join(venv_dir, "Scripts", "pip.exe")
    
    if not os.path.exists(venv_dir) or not os.path.exists(python_exe):
        print("[Env] Virtual environment not found. Initializing .venv...")
        try:
            subprocess.run([sys.executable, "-m", "venv", ".venv"], check=True)
            print("[Env] Virtual environment successfully created.")
        except Exception as e:
            print(f"[Error] Failed to create virtual environment: {e}")
            sys.exit(1)
    else:
        print("[Env] Virtual environment (.venv) verified.")
        
    # 3. Upgrade pip and install requirements
    print("[Env] Installing/checking dependencies from requirements.txt...")
    try:
        # Upgrade pip first
        subprocess.run([python_exe, "-m", "pip", "install", "--upgrade", "pip"], check=True)
        # Install requirements
        subprocess.run([pip_exe, "install", "-r", "requirements.txt"], check=True)
        print("[Env] Dependencies up to date.")
    except Exception as e:
        print(f"[Error] Dependency installation failed: {e}")
        sys.exit(1)
        
    # 4. Launch FastAPI app via Uvicorn
    print("\n[Server] Starting FastAPI application on http://127.0.0.1:8000 ...")
    try:
        # Run uvicorn server
        subprocess.run([
            python_exe, "-m", "uvicorn", 
            "backend.main:app", 
            "--host", "127.0.0.1", 
            "--port", "8000", 
            "--reload"
        ])
    except KeyboardInterrupt:
        print("\n[Server] Shutdown requested by user.")
    except Exception as e:
        print(f"[Error] Server crashed: {e}")

if __name__ == "__main__":
    main()
