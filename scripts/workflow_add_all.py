# %%
import sys
import pathlib
import subprocess
import subprocess
import webbrowser
import time



# %% 
# Run script to look for new publications
subprocess.run(["python", "scripts/discover_candidates.py"], check=True)
if result.returncode != 0:
    print("WARNING: discover_candidates.py failed - SciX may be temporarily "
          "unavailable. You can re-run this cell later.")


# %% 
# Launch publication inclusion review app (non-blocking)
streamlit_process = subprocess.Popen(
    ["streamlit", "run", "scripts/review_candidates.py"]
)
time.sleep(3)  # give the server a moment to start
webbrowser.open("http://localhost:8501")



# %% Stop the inclusion review app when done
streamlit_process.terminate()
streamlit_process.wait()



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
