# Installation & Setup Guide

This guide covers setting up, running, packaging, and deploying the **ROV Remote Controller**.

---

## 1. Running the Server from Source

To run the Python server directly from the source code:

### Step 1: Install Python
Ensure you have **Python 3.8** or higher installed. You can check your version by running:
```bash
python --version
```

### Step 2: Clone the Project
Clone this repository to your host computer:
```bash
git clone https://github.com/IlIGODIlI/Controller.git
cd Controller
```

### Step 3: Set Up a Virtual Environment (Recommended)
Creating a virtual environment isolates the dependencies of this project:

*   **Windows**:
    ```powershell
    python -m venv venv
    .\venv\Scripts\Activate.ps1
    ```
*   **macOS / Linux**:
    ```bash
    python3 -m venv venv
    source venv/bin/activate
    ```

### Step 4: Install Dependencies
Install all required libraries using the package manager `pip`:
```bash
pip install -r requirements.txt
```

### Step 5: Start the Host Server
Execute the server script:
```bash
python src/server.py
```
This will launch a GUI popup displaying the QR code and print connection details to your terminal.

---

## 2. Packaging the Server into an Executable (EXE)

To bundle the server into a standalone executable that runs without requiring Python to be installed on the host PC:

### Step 1: Install PyInstaller
Ensure PyInstaller is installed in your python environment:
```bash
pip install pyinstaller
```

### Step 2: Build the Executable
Run the PyInstaller compiler targeting `src/server.py`. We need to ensure that the static client files are bundled with the executable so the server can serve them:

*   **Windows (PowerShell)**:
    ```powershell
    pyinstaller --onefile --add-data "src/client/index.html;src/client" src/server.py
    ```
*   **macOS / Linux**:
    ```bash
    pyinstaller --onefile --add-data "src/client/index.html:src/client" src/server.py
    ```

*Note on flags:*
*   `--onefile`: Packages the application into a single self-contained executable file.
*   Keep the console window. It shows the pairing address.
*   `--add-data`: Bundles the `index.html` file into the relative virtual directory of the packed binary.

### Step 3: Find the Executable
Once packaging completes:
1.  Navigate to the `/dist` directory in the project root.
2.  Run `server.exe` to boot the server.

---

## 3. Connecting a phone

1. Connect the phone to the same Wi-Fi as the PC.
2. Scan the QR code, or type the full address the server prints, including the `?token=...` part.
3. Bookmarks stop working after a restart, because each run creates a new code.
