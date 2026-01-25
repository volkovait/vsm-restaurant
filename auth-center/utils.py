import bcrypt


# 1. Hashing the password (during user registration)
# bcrypt.gensalt() - соль дописывается в начало хеша пароля так что ее сохранять отдельно не надо
def hash_password(password):
    password_bytes = password.encode('utf-8')
    hashed_bytes = bcrypt.hashpw(password_bytes, salt=bcrypt.gensalt())
    return hashed_bytes.decode('utf-8')

# 2. Verifying the password (during user login)
def verify_password(provided_password: str, stored_hash: str):
    provided_password_bytes = provided_password.encode('utf-8')
    stored_hash_bytes = stored_hash.encode('utf-8')
    if bcrypt.checkpw(provided_password_bytes, stored_hash_bytes):
        return True
    else:
        return False