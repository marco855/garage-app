Set WshShell = CreateObject("WScript.Shell")
WshShell.CurrentDirectory = "C:\Users\slase\Desktop\bici"
WshShell.Run "pythonw -m streamlit run dashboard.py", 0, False
