# File Encryption Feature

This system supports automatic encryption of generated report files using AES-256 encryption with password-based key derivation (PBKDF2).

## Configuration

### Environment Variables (.env file)

```env
# Encryption password - use a strong password
ENCRYPTION_PASSWORD=YourSecurePassword123!

# Enable encryption by default for all reports (optional)
ENCRYPTION_ENABLED_BY_DEFAULT=false
```

### Database Configuration

Enable encryption for specific reports in the `reportconfig` table:

```sql
UPDATE dbo.reportconfig 
SET enable_encryption = 1 
WHERE report_id = 1;
```

## How It Works

1. **CSV Generation**: Report is generated as normal CSV file
2. **Encryption**: If `enable_encryption = 1` in database:
   - File is encrypted using AES-256 with the password from config
   - Original CSV is deleted
   - New file created with `.encrypted` extension
   - Each file gets a unique salt for security
3. **Email**: Encrypted file (if encryption enabled) is attached to email

## Workflow Steps

```
Step 1: Fetch config (checks enable_encryption flag)
Step 2: Execute query
Step 3: Generate CSV file
Step 4: Encrypt file (if enabled) ← NEW STEP
Step 5: Send email (sends encrypted file if encryption was done)
```

## Decrypting Files

### Using the Decrypt Utility

```powershell
# Decrypt a file (output name auto-generated)
python decrypt_file.py output/report.csv.encrypted YourSecurePassword123!

# Decrypt with custom output name
python decrypt_file.py output/report.csv.encrypted YourSecurePassword123! decrypted_report.csv
```

### Programmatic Decryption

```python
from pathlib import Path
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.backends import default_backend
from cryptography.fernet import Fernet
import base64

def decrypt_file(encrypted_path: str, password: str):
    # Read encrypted file
    with open(encrypted_path, "rb") as f:
        salt = f.read(16)  # First 16 bytes are the salt
        encrypted_data = f.read()
    
    # Derive key from password
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=100000,
        backend=default_backend(),
    )
    key = base64.urlsafe_b64encode(kdf.derive(password.encode()))
    
    # Decrypt
    cipher = Fernet(key)
    decrypted_data = cipher.decrypt(encrypted_data)
    
    # Save decrypted file
    output_path = Path(encrypted_path).with_suffix("")
    with open(output_path, "wb") as f:
        f.write(decrypted_data)
```

## Security Features

- **AES-256 encryption**: Industry-standard symmetric encryption
- **PBKDF2 key derivation**: Password-based key derivation with 100,000 iterations
- **Unique salt per file**: Each encrypted file gets a random 16-byte salt
- **Automatic cleanup**: Original unencrypted files are deleted after encryption

## Testing Encryption

### 1. Install Dependencies

```powershell
pip install cryptography>=41.0.0
```

### 2. Enable Encryption for a Report

```sql
-- Enable encryption for report ID 1
UPDATE dbo.reportconfig 
SET enable_encryption = 1 
WHERE report_id = 1;
```

### 3. Set Encryption Password

Edit `.env`:
```env
ENCRYPTION_PASSWORD=TestPassword123!
```

### 4. Run Report

```powershell
# Start worker
python worker.py

# In another terminal, trigger report
python cli_trigger.py --report-id 1
```

### 5. Verify Encrypted File

Check the output directory - you should see files with `.encrypted` extension.

### 6. Decrypt File

```powershell
python decrypt_file.py output/SMFDaily_20251119_143045.csv.encrypted TestPassword123!
```

## Email Behavior

- **Encryption disabled**: CSV file attached to email
- **Encryption enabled**: `.encrypted` file attached to email
- Recipients must use the decrypt utility or have the password to decrypt

## Error Handling

If encryption fails:
- Error is logged
- Original CSV file is retained
- Original CSV is attached to email
- Workflow continues successfully

## Best Practices

1. **Strong Password**: Use a complex password with uppercase, lowercase, numbers, and symbols
2. **Password Management**: Store password securely (Azure Key Vault, environment variable, etc.)
3. **Password Rotation**: Change encryption password periodically
4. **Recipient Communication**: Ensure recipients know the password and have the decrypt utility
5. **File Retention**: Consider archiving encrypted files separately from decrypted ones

## Troubleshooting

### "Encryption enabled but no password configured"
- Set `ENCRYPTION_PASSWORD` in `.env` file
- Restart the worker after changing configuration

### "Decryption failed: Invalid token"
- Wrong password provided
- File may be corrupted
- Verify you're using the same password used for encryption

### Files not being encrypted
- Check `enable_encryption` flag in database: `SELECT enable_encryption FROM dbo.reportconfig WHERE report_id = 1`
- Check worker logs for encryption activity execution
- Verify `encrypt_files` activity is registered in worker.py
