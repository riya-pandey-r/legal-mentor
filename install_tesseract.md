# Tesseract OCR Installation Guide

## What is Tesseract OCR?
Tesseract OCR enables the Legal Mentor application to extract text from scanned documents and images. Without it, the application can only process text-based PDFs.

## Installation Instructions

### Windows (Recommended)

1. **Download Tesseract:**
   - Go to: https://github.com/UB-Mannheim/tesseract/wiki
   - Download the latest Windows installer (tesseract-ocr-w64-setup-v5.x.x.exe)

2. **Install Tesseract:**
   - Run the installer as Administrator
   - Install to the default location: `C:\Program Files\Tesseract-OCR\`
   - Make sure to check "Add to PATH" during installation

3. **Verify Installation:**
   - Open Command Prompt
   - Type: `tesseract --version`
   - You should see version information

4. **Restart the Legal Mentor application**

### Alternative Method (Using Chocolatey)

If you have Chocolatey package manager installed:

```bash
choco install tesseract
```

### Alternative Method (Using pip + manual binary)

1. Install the Python package:
```bash
pip install pytesseract
```

2. Download and install the Tesseract binary from the link above

## Troubleshooting

### Common Issues:

1. **"tesseract is not installed" error:**
   - Make sure Tesseract is installed to the default location
   - Restart your command prompt/IDE after installation
   - Check if tesseract.exe exists in `C:\Program Files\Tesseract-OCR\`

2. **PATH issues:**
   - Add `C:\Program Files\Tesseract-OCR\` to your system PATH
   - Restart the application after changing PATH

3. **Permission issues:**
   - Run the installer as Administrator
   - Make sure the installation directory is accessible

## Benefits of Installing Tesseract

With Tesseract OCR installed, Legal Mentor can:
- ✅ Process scanned PDF documents
- ✅ Extract text from images (PNG, JPG, JPEG)
- ✅ Handle documents that don't have selectable text
- ✅ Provide better analysis of legacy legal documents

## Without Tesseract OCR

Legal Mentor will still work but with limitations:
- ❌ Cannot process scanned documents
- ❌ Cannot extract text from images
- ✅ Can still process text-based PDFs
- ✅ All other features work normally

## Need Help?

If you continue to have issues:
1. Check that tesseract.exe exists in `C:\Program Files\Tesseract-OCR\tesseract.exe`
2. Try running `tesseract --version` in Command Prompt
3. Restart your IDE/application after installation
4. Make sure you have the latest version of the Legal Mentor application