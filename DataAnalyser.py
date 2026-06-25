import tkinter as tk
from tkinter import ttk,messagebox,PhotoImage
from analysis_script import main  # Assuming main is a function in script_opt.py
import os
from dotenv import load_dotenv
from getpass import getpass
import ctypes
import sys
import io
import threading 


# Function to clear logs
def clear_logs():
    log_text.config(state=tk.NORMAL)  # Allow editing
    log_text.delete(1.0, tk.END)  # Delete all text from the Text widget
    log_text.config(state=tk.DISABLED)  # Prevent further editing
    log_text.update_idletasks() 

class LogStream(io.StringIO):
    def __init__(self, text_widget):
        super().__init__()
        self.text_widget = text_widget

    def write(self, message):
        # Check if the text widget is enabled before writing
        if self.text_widget.cget('state') == tk.DISABLED:
            self.text_widget.config(state=tk.NORMAL)
        
        # Insert the message into the Text widget
        self.text_widget.insert(tk.END, message)
        # Scroll to the end of the Text widget
        self.text_widget.yview(tk.END)
        # Force the widget to update immediately
        self.text_widget.update_idletasks()

    def flush(self):
        pass

def run_main():
    # Retrieve values from Tkinter widgets
    database_platform = database_platform_var.get() 
    candidatefilters = can_filter_entry.get().strip() or "1=1"
    companyfilters = com_filter_entry.get().strip() or "1=1"
    contactfilters = con_filter_entry.get().strip() or "1=1"
    jobfilters = job_filter_entry.get().strip() or "1=1"
    assignmentfilters = '1=1'
    dealfilters = deal_filter_entry.get().strip() or "1=1"
    system = system_var.get() 
    database = database_entry.get()
    schema = schema_entry.get()
    # dynamic_column_names = dynamic_column_names_entry.get()
    filename = filename_entry.get()

    processing_thread = threading.Thread(target=main, args=(database_platform, database, schema, filename, system, candidatefilters, companyfilters, contactfilters, jobfilters, assignmentfilters, dealfilters))
    processing_thread.start()


# Create the main Tkinter window
root = tk.Tk()
root.title("Data Analysis Automation")
root.configure(bg='#2c3e50')
root.geometry("770x720")
icon = PhotoImage(file='logo.png')  # Load an image from a file to use as the window icon
root.iconphoto(True, icon)

# Create a frame to hold all the widgets
frame = tk.Frame(root, bg='#2c3e50')
frame.pack(expand=True, fill='both')

default_database_entry = tk.StringVar(value="HouseholdStaffing")
default_schema_entry = tk.StringVar(value="")
default_filename_entry = tk.StringVar(value="HouseholdStaffing")
default_filter_entry = tk.StringVar(value="1=1")

# Create labels and entry widgets for each parameter
tk.Label(frame, text="Database:", bg='#2c3e50', fg='#ecf0f1', font=('Helvetica', 10, 'bold')).grid(row=0, column=0, sticky="w", padx=10, pady=5)
database_entry = tk.Entry(frame, width=100, bg='#f0f4f8', fg='#2c3e50', font=('Helvetica', 8, 'bold'))
database_entry.grid(row=0, column=1)

tk.Label(frame, text="Schema:", bg='#2c3e50', fg='#ecf0f1', font=('Helvetica', 10, 'bold')).grid(row=2, column=0, sticky="w", padx=10, pady=5)
schema_entry = tk.Entry(frame, width=100, bg='#f0f4f8', fg='#2c3e50', font=('Helvetica', 8, 'bold'), textvariable=default_schema_entry)
schema_entry.grid(row=2, column=1)

tk.Label(frame, text="Export File Name:", bg='#2c3e50', fg='#ecf0f1', font=('Helvetica', 10, 'bold')).grid(row=5, column=0, sticky="w", padx=10, pady=5)
filename_entry = tk.Entry(frame, width=100, bg='#f0f4f8', fg='#2c3e50', font=('Helvetica', 8, 'bold'))
filename_entry.grid(row=5, column=1)

tk.Label(frame, text="Database Platform:", bg='#2c3e50', fg='#ecf0f1', font=('Helvetica', 10, 'bold')).grid(row=6, column=0, sticky="w", padx=10, pady=5)
database_platform_var = tk.StringVar(frame)
database_platform_var.set('MySql')  # Default value
platform_options = ttk.Combobox(frame, textvariable=database_platform_var, values=['SqlServer', 'MySql', 'PostgreSQL'], width=97)
platform_options.grid(row=6, column=1)

tk.Label(frame, text="System:", bg='#2c3e50', fg='#ecf0f1', font=('Helvetica', 10, 'bold')).grid(row=7, column=0, sticky="w", padx=10, pady=5)
system_var = tk.StringVar(frame)
system_var.set('Loxo')  # Default value
system_options = ttk.Combobox(frame, textvariable=system_var, values=['BullHorn','Zoho','JobAdder', 'CATS', 'Loxo'], width=97)
system_options.grid(row=7, column=1)


tk.Label(frame, text="Candidate Filter:", bg='#2c3e50', fg='#ecf0f1', font=('Helvetica', 10, 'bold')).grid(row=8, column=0, sticky="w", padx=10, pady=5)
can_filter_entry = tk.Entry(frame, width=100, bg='#f0f4f8', fg='#2c3e50', font=('Helvetica', 8, 'bold'))
can_filter_entry.grid(row=8, column=1)

tk.Label(frame, text="Company Filter:", bg='#2c3e50', fg='#ecf0f1', font=('Helvetica', 10, 'bold')).grid(row=9, column=0, sticky="w", padx=10, pady=5)
com_filter_entry = tk.Entry(frame, width=100, bg='#f0f4f8', fg='#2c3e50', font=('Helvetica', 8, 'bold'))
com_filter_entry.grid(row=9, column=1)

tk.Label(frame, text="Contact Filter:", bg='#2c3e50', fg='#ecf0f1', font=('Helvetica', 10, 'bold')).grid(row=10, column=0, sticky="w", padx=10, pady=5)
con_filter_entry = tk.Entry(frame, width=100, bg='#f0f4f8', fg='#2c3e50', font=('Helvetica', 8, 'bold'))
con_filter_entry.grid(row=10, column=1)

tk.Label(frame, text="Job Filter:", bg='#2c3e50', fg='#ecf0f1', font=('Helvetica', 10, 'bold')).grid(row=11, column=0, sticky="w", padx=10, pady=5)
job_filter_entry = tk.Entry(frame, width=100, bg='#f0f4f8', fg='#2c3e50', font=('Helvetica', 8, 'bold'))
job_filter_entry.grid(row=11, column=1)

tk.Label(frame, text="Deal Filter:", bg='#2c3e50', fg='#ecf0f1', font=('Helvetica', 10, 'bold')).grid(row=12, column=0, sticky="w", padx=10, pady=5)
deal_filter_entry = tk.Entry(frame, width=100, bg='#f0f4f8', fg='#2c3e50', font=('Helvetica', 8, 'bold'))
# deal_filter_entry = tk.Entry(frame, width=100, bg='#f0f4f8', fg='#2c3e50', font=('Helvetica', 8, 'bold'), textvariable=default_filter_entry)
deal_filter_entry.grid(row=12, column=1)

# Create a button to run the main function
run_button = tk.Button(frame,
                       text="Run",
                       command=run_main,
                       width=30,
                       bg='#000111',
                       fg='#ffffff',
                       font=('Helvetica', 10, 'bold'),
                       relief='raised',
                       bd=4,
                       padx=10,
                       pady=4,
                       highlightbackground='#ffffff',
                       highlightthickness=2)

run_button.grid(row=13, column=0, columnspan=2, padx=10, pady=5)

log_text = tk.Text(frame, wrap=tk.WORD, height=20, width=80, bg='#000000', fg='#ff0000', font=('Courier', 10))
log_text.grid(row=14, column=0, columnspan=2, padx=10, pady=5, sticky="nsew")

# Configure grid to expand properly
frame.grid_rowconfigure(15, weight=1)
frame.grid_columnconfigure(2, weight=1)

# Apply console-like styling to the Text widget
log_text.tag_configure('red_text', foreground='#ff0000')
log_text.configure(insertbackground='white')

# Button to clear logs
clear_button = tk.Button(frame, text="Clear Logs", command=clear_logs, bg='#ff0000', fg='#ffffff')
clear_button.grid(row=15, column=0, columnspan=2, padx=10, pady=5)

log_stream = LogStream(log_text)
sys.stdout = log_stream
sys.stderr = log_stream

# Start the Tkinter event loop
root.mainloop()
