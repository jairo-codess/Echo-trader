import streamlit as st

def _client():
    if not st.secrets.get("SUPABASE_URL") or not st.secrets.get("SUPABASE_KEY"):
        return None
    from supabase import create_client
    return create_client(st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_KEY"])

def load_state():
    try:
        client = _client()
        if client is None:
            return None, "Supabase not configured; account persistence is unavailable."
        result = client.table("bot_state").select("state").eq("id","main").maybe_single().execute()
        return (result.data.get("state"), "Loaded saved account from Supabase.") if result and result.data else (None, "No saved account found.")
    except Exception as exc:
        return None, f"Load failed: {exc}"

def save_state(state):
    try:
        client = _client()
        if client is None:
            return False, "Supabase not configured; changes remain in this app session."
        client.table("bot_state").upsert({"id":"main","state":state}).execute()
        return True, "Saved to Supabase."
    except Exception as exc:
        return False, f"Save failed: {exc}"
