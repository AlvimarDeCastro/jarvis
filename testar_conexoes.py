"""Testa as conexões do OpenJarvis: Gemini e Graph API (Facebook)."""
import os, urllib.request, json
from openjarvis.engine.cloud import CloudEngine
from openjarvis.core.types import Message, Role

r = CloudEngine().generate([Message(role=Role.USER, content="Diga apenas: Jarvis online")],
                           model="gemini-3.5-flash-lite")
print("Gemini:", r.get("content"))

token = os.environ.get("WHATSAPP_ACCESS_TOKEN", "")
req = urllib.request.Request("https://graph.facebook.com/v21.0/me?fields=id,name",
                             headers={"Authorization": f"Bearer {token}"} if token else {})
print("Graph API:", json.load(urllib.request.urlopen(req)))
