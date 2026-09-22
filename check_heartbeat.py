import sqlite3
conn = sqlite3.connect('agi_state.db')
c = conn.cursor()
c.execute("SELECT agent, last_seen, status FROM agent_heartbeat WHERE agent='ExecutionAgent'")
r = c.fetchone()
print('Agent:', r[0] if r else 'None')
print('Last seen:', r[1] if r else 'None')
print('Status:', r[2] if r else 'None')
conn.close()