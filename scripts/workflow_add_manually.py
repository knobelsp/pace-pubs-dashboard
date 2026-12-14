# %%
import sys
import pathlib
import subprocess
import subprocess
import webbrowser
import time



# %% 
# Run script to manually add from manual_additions.txt doi list
subprocess.run(["python", "scripts/add_manual_citations.py"], check=True)



# %% 
# Launch categorizationreview app (non-blocking)
streamlit_process = subprocess.Popen(
    ["streamlit", "run", "scripts/categorize_publications.py"]
)
time.sleep(3)  # give the server a moment to start
webbrowser.open("http://localhost:8501")



# %% Stop the review app when done
streamlit_process.terminate()
streamlit_process.wait()



# %%
# refresh citation counts
subprocess.run(["python", "scripts/refresh_citations.py"], check=True)



# %%
# rebuild the dashboard data
subprocess.run(["python", "scripts/build_dashboard_data.py"], check=True)


############################## now update git ###################################
