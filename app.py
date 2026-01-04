import streamlit as st
from google import genai
import json


conn = st.connection("snowflake")


@st.cache_data()
def get_real_hackers():
    query = (
        "SELECT ID, NAME,BIO, GOAL, SKILLS, PAST_PROJECTS, IDEAS FROM HACKER_PROFILES"
    )
    df = conn.query(query)
    # Convert Uppercase Snowflake columns to lowercase dicts to match your app logic
    return df.to_dict("records")


real_hackers = get_real_hackers()


# --- LOGIC PART: The Architect ---

gemini_api_key = st.secrets["GEMINI_API_KEY"]

# NEW: Initializing Session State to store teams and track the current page
if "teams" not in st.session_state:
    st.session_state.teams = []  # Stores the list of all generated team objects
if "view" not in st.session_state:
    st.session_state.view = "gallery"  # Tracks if we are on 'gallery' or 'detail' page
if "current_user" not in st.session_state:
    st.session_state.current_user = None  # Tracks who is "logged in"
if "shortlists" not in st.session_state:
    st.session_state.shortlists = {}


def get_team_structure(user_idea, matches, user_name):
    client = genai.Client(api_key=gemini_api_key)

    # Prepare the candidates for the AI
    # .get() allows us to check for both 'ID' and 'id' safely
    context = ""
    for m in matches:
        # Normalize keys just in case
        c_id = m.get("ID") or m.get("id")
        c_name = m.get("NAME") or m.get("name")
        c_skills = m.get("SKILLS") or m.get("skills")
        c_proj = m.get("PAST_PROJECTS") or m.get("past_projects")
        context += (
            f"Candidate ID {c_id}: {c_name}. Skills: {c_skills}. Projects: {c_proj}\n"
        )

    prompt = f"""
    Act as a Startup CTO. The user {user_name} wants to build: {user_idea}.
    Pick the BEST 2 candidates to join the user.
    
    RETURN ONLY A JSON OBJECT with this structure:
    {{
      "team_name": "string",
      "members": [
        {{"name": "{user_name}", "role": "Specific Technical Role", "why": "reason"}},
        {{"name": "CandidateName", "role": "Specific Technical Role", "why": "reason"}},
        {{"name": "CandidateName", "role": "Specific Technical Role", "why": "reason"}}
      ],
      "synergy": "One sentence summary.",
      "gap": "A Markdown bulleted list of 2-3 specific technical or soft skills missing from this trio."
    }}
    
    Candidates:
    {context}
    """

    response = client.models.generate_content(model="gemini-2.5-flash", contents=prompt)
    # Clean the response to ensure it's pure JSON
    clean_json = response.text.replace("```json", "").replace("```", "").strip()
    return json.loads(clean_json)


# NEW: Navigation Helper Functions
def show_details(index):
    st.session_state.selected_team_index = index
    st.session_state.view = "detail"


def show_gallery():
    st.session_state.view = "gallery"


@st.dialog("Hacker Profile")
def show_hacker_popup(hacker):
    st.subheader(f"🟢 {hacker['NAME']}")
    st.write(f"**Bio:** {hacker['BIO']}")
    st.write(f"**Skills:** {hacker['SKILLS']}")
    st.write(f"**Goal:** {hacker['GOAL']}")
    st.write("**Experience:**")
    st.write(hacker["PAST_PROJECTS"])
    st.write("**Project Idea:**")
    st.info(hacker["IDEAS"])
    if st.button("Close"):
        st.rerun()


st.sidebar.title("🤝 AI Team Architect")
st.sidebar.title("👤 Current User")
hacker_names = [h["NAME"] for h in real_hackers]
selected_name = st.sidebar.selectbox("Login as:", ["Select a Hacker"] + hacker_names)


if selected_name != "Select a Hacker":
    st.session_state.current_user = next(
        h for h in real_hackers if h["NAME"] == selected_name
    )
    st.sidebar.success(f"Logged in as {st.session_state.current_user['NAME']}")
    # st.sidebar.info(f"💡 Idea: {st.session_state.current_user['IDEAS']}")


# --- UI PART: The Dashboard ---
st.set_page_config(layout="wide")
if not st.session_state.current_user:
    st.title("🤝 Welcome to AI Team Architect")
    st.info("Please select your profile in the sidebar to start building teams.")
else:
    if st.session_state.view == "gallery":
        st.title(f"🚀 {st.session_state.current_user['NAME']}'s Team Gallery")

        with st.expander("👥 Community Directory & Search"):
            search_query = st.text_input(
                "🔍 Search hackers...",
                placeholder="Search name or skill",
                label_visibility="collapsed",
            )

            # Filter logic
            filtered = [
                h
                for h in real_hackers
                if search_query.lower() in h["NAME"].lower()
                or search_query.lower() in h["SKILLS"].lower()
            ]

            st.write(f"Showing {len(filtered)} hackers")

            # Fixed-height scrollable area
            with st.container(height=300, border=False):
                dir_cols = st.columns(3)
                for i, h in enumerate(filtered):
                    with dir_cols[i % 3]:
                        # Using a container with a border for the "Card" feel
                        with st.container(border=True):
                            # Ensure Name is always 1 line
                            st.markdown(f"**{h['NAME'][:20]}**")

                            # Ensure Skills are always exactly 2 lines (approx 50 chars)
                            display_skills = (
                                (h["SKILLS"][:47] + "...")
                                if len(h["SKILLS"]) > 50
                                else h["SKILLS"]
                            )
                            st.caption(f"🛠️ {display_skills}")

                            # Fixed size button to trigger the popup
                            if st.button(
                                "View Profile",
                                key=f"view_{h['ID']}",
                                use_container_width=True,
                            ):
                                show_hacker_popup(h)

        with st.expander("✨ Architect a New Team", expanded=True):
            st.subheader("Confirm Your Profile Details")

            # 1. Input Fields
            updated_bio = st.text_area(
                "Professional Bio:",
                value=st.session_state.current_user.get("BIO", ""),
            )
            updated_skills = st.text_input(
                "My Current Skills:", value=st.session_state.current_user["SKILLS"]
            )
            updated_projects = st.text_area(
                "My Experience:",
                value=st.session_state.current_user["PAST_PROJECTS"],
                height=68,
            )
            updated_goal = st.text_input(
                "Goal:", value=st.session_state.current_user.get("GOAL", "")
            )
            idea = st.text_input(
                "Project Idea:", value=st.session_state.current_user["IDEAS"]
            )

            # 2. Button Row
            col1, col2 = st.columns(2)

            with col1:
                if st.button("💾 Save Profile Updates", use_container_width=True):
                    # SQL Update using the raw cursor
                    update_sql = f"""
                        UPDATE HACKER_PROFILES 
                        SET SKILLS = '{updated_skills.replace("'", "''")}', 
                            PAST_PROJECTS = '{updated_projects.replace("'", "''")}', 
                            IDEAS = '{idea.replace("'", "''")}',
                            BIO = '{updated_bio.replace("'", "''")}',
                            GOAL = '{updated_goal.replace("'", "''")}'
                        WHERE ID = {st.session_state.current_user["ID"]}
                    """

                    # FIX: Use cursor().execute() instead of conn.query()
                    with conn.cursor() as cur:
                        cur.execute(update_sql)

                    st.cache_data.clear()

                    # Update local state so UI is fresh
                    st.session_state.current_user["SKILLS"] = updated_skills
                    st.session_state.current_user["PAST_PROJECTS"] = updated_projects
                    st.session_state.current_user["IDEAS"] = idea
                    st.session_state.current_user["BIO"] = updated_bio
                    st.session_state.current_user["GOAL"] = updated_goal

                    st.toast("Profile saved to Snowflake!", icon="✅")

            with col2:
                if st.button("🚀 Form Team", use_container_width=True, type="primary"):
                    # 1. First, save any changes to the DB so the AI has the latest info
                    update_sql = f"""
                        UPDATE HACKER_PROFILES 
                        SET SKILLS = '{updated_skills.replace("'", "''")}', 
                            PAST_PROJECTS = '{updated_projects.replace("'", "''")}', 
                            IDEAS = '{idea.replace("'", "''")}'
                        WHERE ID = {st.session_state.current_user["ID"]}
                    """
                    with conn.cursor() as cur:
                        cur.execute(update_sql)

                    # Sync local state and cache
                    st.cache_data.clear()
                    st.session_state.current_user["SKILLS"] = updated_skills
                    st.session_state.current_user["PAST_PROJECTS"] = updated_projects
                    st.session_state.current_user["IDEAS"] = idea

                    with st.spinner(
                        "🔍 Snowflake Cortex is searching for best matches..."
                    ):
                        # 2. TRIGGER CORTEX SEARCH
                        # This finds the top 5 hackers most semantically relevant to the 'idea'
                        search_sql = f"""
                            SELECT PARSE_JSON(SNOWFLAKE.CORTEX.SEARCH_PREVIEW(
                                'HACKER_SEARCH_SERVICE', 
                                '{{ "query": "{idea},have:{updated_skills} and experience:{updated_projects}", "columns": ["ID", "NAME","BIO", "SKILLS","GOAL", "PAST_PROJECTS", "IDEAS"], "limit": 5 }}'
                            ))['results']
                        """
                        search_results = conn.query(search_sql)

                        # Convert the JSON result from Snowflake into a Python list
                        candidates_raw = json.loads(search_results.iloc[0, 0])

                        # 3. Filter out the current user (just in case they appeared in search)
                        candidates = []
                        my_id = str(
                            st.session_state.current_user.get("ID")
                            or st.session_state.current_user.get("id")
                        )
                        for c in candidates_raw:
                            # 1. Force all keys to uppercase for THIS candidate
                            normalized = {k.upper(): v for k, v in c.items()}

                            # 2. Extract the ID safely from the normalized dict
                            cand_id = str(normalized.get("ID"))

                            # 3. Only add if it's NOT the current user
                            if cand_id != my_id:
                                candidates.append(normalized)

                    # 4. Run the AI Architect
                    with st.spinner("AI is evaluating team chemistry..."):
                        new_team = get_team_structure(
                            idea, candidates, st.session_state.current_user["NAME"]
                        )
                        current_uid = st.session_state.current_user["ID"]
                        new_team["owner_id"] = st.session_state.current_user["ID"]

                        st.session_state.shortlists[current_uid] = candidates

                        st.session_state.teams.append(new_team)
                        st.balloons()
                        st.rerun()

        st.divider()

        user_id = st.session_state.current_user["ID"]
        my_shortlist = st.session_state.shortlists.get(user_id, [])
        if my_shortlist:
            with st.expander(
                "🔍 AI Teammate Shortlist (Your Top Matches)", expanded=True
            ):
                st.write(
                    "These hackers were the most relevant matches for your project vision:"
                )

                short_cols = st.columns(len(my_shortlist))
                for i, cand in enumerate(my_shortlist):
                    with short_cols[i]:
                        with st.container(border=True):
                            # Safe retrieval with fallback for normalization casing
                            c_name = cand.get("NAME") or cand.get("name") or "Hacker"
                            c_skills = cand.get("SKILLS") or cand.get("skills") or ""

                            st.markdown(f"**{c_name}**")
                            st.caption(f"🛠️ {str(c_skills)[:30]}...")

                            if st.button("Details", key=f"short_{i}"):
                                show_hacker_popup(cand)

        # NEW: The Gallery Grid (3 cards per row)
        my_teams = [
            t
            for t in st.session_state.teams
            if t.get("owner_id") == st.session_state.current_user["ID"]
        ]
        my_teams.reverse()

        if not my_teams:
            st.info(
                "You haven't architected any teams yet. Use the tool above to create your first blueprint!"
            )
        else:
            st.subheader("Your Saved Blueprints")
            cols = st.columns(3)

            for idx, team in enumerate(my_teams):
                # 2. Match: Find the REAL position of this team in the main 'teams' list
                # We need this so the "View Details" button knows which one to open.
                original_idx = st.session_state.teams.index(team)

                with cols[idx % 3]:
                    with st.container(border=True):
                        st.subheader(team["team_name"])
                        st.write(f"🧬 {team['synergy'][:60]}...")

                        # 3. Action: Switch to Detail View
                        st.button(
                            "View Full Blueprint",
                            key=f"btn_{original_idx}",
                            on_click=show_details,
                            args=(original_idx,),
                        )

    elif st.session_state.view == "detail":
        # NEW: Back button to return to the list
        if st.button("← Back to Gallery"):
            show_gallery()
            st.rerun()

        # Get the specific team the user clicked on
        team_data = st.session_state.teams[st.session_state.selected_team_index]

        st.header(f"Team: {team_data['team_name']}")

        # Display Team Members (Original Logic)
        cols = st.columns(len(team_data["members"]))
        for i, member in enumerate(team_data["members"]):
            with cols[i]:
                st.info(f"**{member['name']}**")
                st.caption(f"Role: {member['role']}")
                if "why" in member:
                    st.write(f"*{member['why']}*")

        st.divider()
        col_a, col_b = st.columns(2)
        with col_a:
            st.success(f"**Team Synergy:** {team_data['synergy']}")
        with col_b:
            gap_info = f"**Missing Gaps:**\n\n{team_data['gap']}"
            st.warning(gap_info)
