"""Clients Supabase portant le jeton d'un seul utilisateur."""
from services.auth import create_client
def client_for_token(access_token):
    client = create_client()
    client.postgrest.auth(access_token)
    return client
