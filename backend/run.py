"""
TrendifyAI — Server Entry Point
Run this file to start the backend server: python run.py

► Committee: Open this file to change the server host/port.
"""

import uvicorn

if __name__ == "__main__":
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
