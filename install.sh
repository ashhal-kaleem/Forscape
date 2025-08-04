#!/bin/bash

# Detect OS type
OS_TYPE=$(uname)

# 1. Check if Python is installed
if ! command -v python3 &> /dev/null
then
    echo "Python3 is not installed. Please install it first."
    exit 1
fi

# 2. Create virtual environment
echo "Creating virtual environment..."
python3 -m venv venv

# 3. Activate virtual environment
echo "Activating virtual environment..."
if [[ "$OS_TYPE" == "Linux" || "$OS_TYPE" == "Darwin" ]]; then
    source venv/bin/activate
elif [[ "$OS_TYPE" == "MINGW64_NT"* || "$OS_TYPE" == "MSYS_NT"* ]]; then
    source venv/Scripts/activate
else
    echo "Unsupported OS. Please activate the virtual environment manually."
    exit 1
fi

# 4. Upgrade pip
echo "Upgrading pip..."
pip install --upgrade pip

# 5. Install dependencies
if [ -f "requirements.txt" ]; then
    echo "Installing dependencies from requirements.txt..."
    pip install -r requirements.txt
else
    echo "No requirements.txt file found. Skipping package installation."
fi

# 6. Done
echo "Setup complete. Run your game from within this virtual environment."
echo "To deactivate, type: deactivate"