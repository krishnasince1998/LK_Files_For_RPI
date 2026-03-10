import os
from cryptography.fernet import Fernet

# Default location for the key file (hidden folder in the user's home directory)
KEY_FOLDER = os.path.expanduser('~/.key')
KEY_PATH = os.path.join(KEY_FOLDER, 'fernet_key')

# Ensure the key folder exists
if not os.path.exists(KEY_FOLDER):
    os.makedirs(KEY_FOLDER)

# Generate and store the key if it doesn't already exist
def generate_and_store_key():
    # Check if key already exists in the default location
    if os.path.exists(KEY_PATH):
        print("Key already exists in the default location. Skipping key generation.")
        return

    # Generate a new Fernet encryption key
    key = Fernet.generate_key()
    print("Your generated key:", key.decode())

    # Store the key in the default location
    with open(KEY_PATH, 'wb') as key_file:
        key_file.write(key)  # Save the key as bytes

    print(f"Key has been saved to {KEY_PATH}. It will persist across reboots.")

# Load the key from the default location
def load_key():
    if not os.path.exists(KEY_PATH):
        raise ValueError(f"Encryption key not found in {KEY_PATH}. Please generate the key first.")
    
    with open(KEY_PATH, 'rb') as key_file:
        key = key_file.read()  # Load the key as bytes
    return key

# Encrypt data using the loaded key
def encrypt_data(data):
    key = load_key()
    fernet = Fernet(key)
    encrypted_data = fernet.encrypt(data.encode())  # Encrypt the string data
    return encrypted_data

# Decrypt data using the loaded key
def decrypt_data(encrypted_data):
    key = load_key()
    fernet = Fernet(key)
    decrypted_data = fernet.decrypt(encrypted_data).decode()  # Decrypt the data to string
    return decrypted_data

# Example usage
if __name__ == '__main__':
    # Step 1: Generate and store the key (only needed once)
    generate_and_store_key()

    # Step 2: Use encryption and decryption functions
    data = "Sensitive Information"  # Example data to encrypt

    # Encrypt the data
    encrypted = encrypt_data(data)
    print(f"Encrypted Data: {encrypted}")

    # Decrypt the data
    decrypted = decrypt_data(encrypted)
    print(f"Decrypted Data: {decrypted}")
