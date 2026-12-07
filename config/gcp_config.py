"""GCP-specific configuration."""

from .settings import Settings


class GCPConfig:
    """GCP configuration helper."""
    
    def __init__(self):
        self.project_id = Settings.GCP_PROJECT_ID
        self.region = Settings.GCP_REGION
        self.vertex_ai_location = Settings.VERTEX_AI_LOCATION
    
    def get_vertex_ai_config(self) -> dict:
        """Get Vertex AI configuration."""
        return {
            "project": self.project_id,
            "location": self.vertex_ai_location,
        }
    
    def get_storage_bucket(self) -> str:
        """Get Cloud Storage bucket name."""
        return Settings.STORAGE_BUCKET

