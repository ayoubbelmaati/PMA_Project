"""Historique Supabase, protégé en plus par RLS."""
def create_conversation(client,user_id,title,project_id=None):
    row={"user_id":user_id,"title":title}
    if project_id: row["project_id"]=project_id
    rows=client.table("conversations").insert(row).select("id").execute().data
    if not rows: raise RuntimeError("Impossible de créer la conversation.")
    return str(rows[0]["id"])
def list_conversations(client,user_id,limit=30):
    return client.table("conversations").select("id,title,project_id").eq("user_id",user_id).order("updated_at",desc=True).limit(limit).execute().data or []
def get_messages(client,conv_id,user_id):
    rows=client.table("messages").select("role,content,sources").eq("conversation_id",conv_id).eq("user_id",user_id).order("created_at").execute().data or []
    return [{"role":r["role"],"content":r["content"],"sources":r.get("sources") or []} for r in rows]
def get_project_context(client,user_id,project_id):
    rows=client.table("projects").select("name,objective,plan").eq("id",project_id).eq("user_id",user_id).limit(1).execute().data or []
    return rows[0] if rows else None
def add_message(client,conv_id,user_id,role,content,sources=None):
    client.table("messages").insert({"conversation_id":conv_id,"user_id":user_id,"role":role,"content":content,"sources":sources or []}).execute()
def delete_conversation(client,conv_id,user_id):
    rows=client.table("conversations").delete().eq("id",conv_id).eq("user_id",user_id).select("id").execute().data
    return bool(rows)

