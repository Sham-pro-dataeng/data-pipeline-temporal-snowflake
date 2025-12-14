"""
Utility script to decrypt encrypted report files.
Usage: python decrypt_file.py <encrypted_file_path> <password> [output_path]
"""

import sys
from pathlib import Path
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.backends import default_backend
from cryptography.fernet import Fernet
import base64


def decrypt_file(encrypted_file_path: str, password: str, output_path: str = None):
    """
    Decrypt a file that was encrypted by the encrypt_files activity.

    Args:
        encrypted_file_path: Path to the encrypted file
        password: Password used for encryption
        output_path: Optional output path (defaults to original name without .encrypted)
    """
    encrypted_path = Path(encrypted_file_path)

    if not encrypted_path.exists():
        print(f"Error: File not found: {encrypted_file_path}")
        return False

    # Determine output path
    if output_path:
        decrypted_path = Path(output_path)
    else:
        # Remove .encrypted extension
        if encrypted_path.suffix == ".encrypted":
            decrypted_path = encrypted_path.with_suffix("")
        else:
            decrypted_path = encrypted_path.with_suffix(
                encrypted_path.suffix + ".decrypted"
            )

    try:
        # Read encrypted file
        with open(encrypted_path, "rb") as f:
            # First 16 bytes are the salt
            salt = f.read(16)
            encrypted_data = f.read()

        # Derive key from password using same method as encryption
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=100000,
            backend=default_backend(),
        )
        key = base64.urlsafe_b64encode(kdf.derive(password.encode()))

        # Create Fernet cipher
        cipher = Fernet(key)

        # Decrypt data
        decrypted_data = cipher.decrypt(encrypted_data)

        # Write decrypted file
        with open(decrypted_path, "wb") as f:
            f.write(decrypted_data)

        print(f"✓ File decrypted successfully")
        print(f"  Input:  {encrypted_path}")
        print(f"  Output: {decrypted_path}")
        return True

    except Exception as e:
        print(f"✗ Decryption failed: {str(e)}")
        print(f"  Make sure you're using the correct password")
        return False


def main():
    if len(sys.argv) < 3:
        print(
            "Usage: python decrypt_file.py <encrypted_file_path> <password> [output_path]"
        )
        print()
        print("Examples:")
        print("  python decrypt_file.py output/report.csv.encrypted MyPassword123!")
        print(
            "  python decrypt_file.py output/report.csv.encrypted MyPassword123! decrypted_report.csv"
        )
        sys.exit(1)

    encrypted_file = sys.argv[1]
    password = sys.argv[2]
    output_file = sys.argv[3] if len(sys.argv) > 3 else None

    success = decrypt_file(encrypted_file, password, output_file)
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
