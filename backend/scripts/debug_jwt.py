import jwt
print(f"JWT Module Path: {jwt.__file__}")
print(f"JWT Attributes: {dir(jwt)}")
try:
    print(f"Encode test: {jwt.encode({'test': 1}, 'key')}")
except Exception as e:
    print(f"Error: {e}")
