"""Run the API Gateway server.

Usage:
    python run_api.py
"""

from api.api_server import app
import uvicorn

if __name__ == "__main__":
    print("=" * 60)
    print("🚀 Starting Proposal Evaluation API Gateway")
    print("=" * 60)
    print("\n📍 Server URLs:")
    print("   • Test UI:  http://localhost:8000")
    print("   • API:      http://localhost:8000/api/v1")
    print("   • Docs:     http://localhost:8000/docs")
    print("\n" + "=" * 60 + "\n")
    
    uvicorn.run(app, host="0.0.0.0", port=8000)

