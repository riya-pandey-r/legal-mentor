@echo off
echo ========================================
echo Tesseract OCR Installation Guide
echo ========================================
echo.
echo This script will guide you through installing Tesseract OCR on Windows.
echo.
echo Step 1: Download Tesseract OCR
echo --------------------------------
echo Please visit: https://github.com/UB-Mannheim/tesseract/wiki
echo Download the latest Windows installer (tesseract-ocr-w64-setup-v5.x.x.exe)
echo.
echo Step 2: Install Tesseract
echo -------------------------
echo 1. Run the downloaded installer as Administrator
echo 2. Install to the default location: C:\Program Files\Tesseract-OCR\
echo 3. Make sure to check "Add to PATH" during installation
echo.
echo Step 3: Verify Installation
echo ---------------------------
echo After installation, open a new Command Prompt and run:
echo   tesseract --version
echo.
echo Step 4: Restart Legal Mentor
echo ----------------------------
echo Close and restart the Legal Mentor application
echo.
echo ========================================
echo Alternative: Using Chocolatey
echo ========================================
echo If you have Chocolatey installed, you can run:
echo   choco install tesseract
echo.
echo ========================================
echo Alternative: Using winget
echo ========================================
echo If you have winget (Windows Package Manager), you can run:
echo   winget install UB-Mannheim.TesseractOCR
echo.
pause