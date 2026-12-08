# BSCOOL Mini Outreach Agent
1. pip install -r requirements.txt
2. Get a free key at aistudio.google.com, then: export GEMINI_API_KEY=your_key   (Windows: set GEMINI_API_KEY=your_key)
3. Edit settings.json (brand, country, customer type). Fill in the FILL IN fields.
4. python agent.py          -> creates drafts.json
5. streamlit run app.py     -> review, approve, reject, edit, add notes -> decisions.json
Set "mock_mode": true in settings.json to test without an API key.
The agent has no email sending code. It stops at drafts.
