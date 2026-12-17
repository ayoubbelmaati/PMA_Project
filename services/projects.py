"""Opérations de projet dans Supabase (les politiques RLS restent la frontière de sécurité)."""
from datetime import datetime, timezone
def list_projects(client, user_id):
    return client.table("projects").select("*").eq("user_id",user_id).order("updated_at",desc=True).execute().data or []
def list_analytics_projects(client, user_id):
    return (client.table("projects").select("id,name,starts_on,duration_days,budget")
            .eq("user_id",user_id).order("updated_at",desc=True).execute().data or [])
def get_project(client, user_id, project_id):
    rows=client.table("projects").select("*").eq("user_id",user_id).eq("id",project_id).limit(1).execute().data or []
    return rows[0] if rows else None
def create_project(client, user_id, data):
    # La méthode est stockée dans les métadonnées JSON du plan pour rester
    # compatible avec les tables Supabase déjà déployées.
    row={key:value for key,value in data.items() if key != "methodology"}
    row["user_id"]=user_id
    rows=client.table("projects").insert(row).select("*").execute().data
    if not rows: raise RuntimeError("Impossible d'enregistrer le projet.")
    return rows[0]
def update_plan(client,user_id,project_id,plan):
    rows=(client.table("projects").update({"plan":plan,"updated_at":datetime.now(timezone.utc).isoformat()}).eq("user_id",user_id).eq("id",project_id).select("*").execute().data)
    if not rows: raise RuntimeError("Le projet n'a pas pu être mis à jour.")
    return rows[0]


