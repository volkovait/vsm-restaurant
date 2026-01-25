import bcrypt


salt = b'$2b$12$VIhL188fNcUz9/RapLl.v.'

# 1. Hashing the password (during user registration)
def hash_password(password):
    password_bytes = password.encode('utf-8')
    hashed_bytes = bcrypt.hashpw(password_bytes, salt)
    return hashed_bytes.decode('utf-8')

# 2. Verifying the password (during user login)
def verify_password(provided_password, stored_hash):
    provided_password_bytes = provided_password.encode('utf-8')
    stored_hash_bytes = stored_hash.encode('utf-8')

    if bcrypt.checkpw(provided_password_bytes, stored_hash_bytes):
        return True
    else:
        return False