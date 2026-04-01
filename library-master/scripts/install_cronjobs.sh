#!/bin/bash

# This script installs the cron jobs defined in the scripts/crontab_* files.
# It first removes all existing cron jobs for the user and then adds the new ones.

echo "🚨 WARNING: This will remove all existing cron jobs for the current user."
echo "Press Ctrl+C to cancel within 5 seconds..."

# Remove all existing cron jobs
crontab -r
echo "🗑️ All existing cron jobs have been removed."

# Get the directory of the script to ensure paths are correct
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" &> /dev/null && pwd )"

# --- Project Path Configuration ---
PROJECT_PATH=""

# Try to guess the project path (assuming script is in project_root/scripts)
if [ -d "$SCRIPT_DIR/.." ]; then
    PROJECT_PATH="$( cd "$SCRIPT_DIR/.." &> /dev/null && pwd )"
fi

while true; do
    if [ -z "$PROJECT_PATH" ]; then
        read -p "Please enter the absolute path to your project root (e.g., /home/user/my_project): " USER_INPUT_PATH
    else
        read -p "Is this the correct project root path? ($PROJECT_PATH) [Y/n]: " CONFIRM_PATH
        if [[ "$CONFIRM_PATH" =~ ^[Nn]$ ]]; then
            read -p "Please enter the absolute path to your project root: " USER_INPUT_PATH
        else
            USER_INPUT_PATH="$PROJECT_PATH"
        fi
    fi

    if [ -d "$USER_INPUT_PATH" ] && [ -f "$USER_INPUT_PATH/pyproject.toml" ]; then
        PROJECT_PATH="$USER_INPUT_PATH"
        echo "✅ Project path set to: $PROJECT_PATH"
        break
    else
        echo "❌ Invalid path. Please ensure it's an existing directory and contains 'pyproject.toml'."
        PROJECT_PATH=""
    fi
done

# Ensure the logs directory exists
echo "🔧 Ensuring logs directory exists at $PROJECT_PATH/logs..."
mkdir -p "$PROJECT_PATH/logs"

# --- End Project Path Configuration ---

# Find all crontab configuration files in the scripts directory
CRONTAB_FILES=$(find "$SCRIPT_DIR" -type f -name "crontab_*")

if [ -z "$CRONTAB_FILES" ]; then
    echo "No crontab files (crontab_*) found in the scripts directory."
    exit 0
fi

# Get the current system cron jobs for the user
CURRENT_CRONS=$(crontab -l 2>/dev/null)
NEW_CRONS_ADDED=false

# First, add PATH environment variable for cron jobs
echo "🔧 Setting up PATH environment variable for cron..."

# Detect PM2 installation path
PM2_PATH=$(which pm2 2>/dev/null)
if [ -n "$PM2_PATH" ]; then
    PM2_BIN_DIR=$(dirname "$PM2_PATH")
    echo "📍 Found PM2 at: $PM2_PATH"
    PATH_LINE="PATH=$PM2_BIN_DIR:/usr/local/bin:/usr/bin:/bin"
else
    echo "⚠️  PM2 not found in current PATH, using default paths"
    PATH_LINE="PATH=/usr/local/bin:/usr/bin:/bin"
fi

(crontab -l 2>/dev/null | grep -v "^PATH=" ; echo "$PATH_LINE") | crontab -
echo "✅ PATH set to: $PATH_LINE"
echo ""

echo "🔎 Checking for cron jobs to install..."

# Loop through each found crontab file
for FILE in $CRONTAB_FILES; do
    # Read each line (job definition) in the file
    while IFS= read -r line || [[ -n "$line" ]]; do
        # Replace the placeholder with the actual project path
        PROCESSED_LINE=$(echo "$line" | sed "s|__PROJECT_PATH__|$PROJECT_PATH|")

        # Trim leading/trailing whitespace from the line
        job=$(echo "$PROCESSED_LINE" | sed 's/^[ 	]*//;s/[ 	]*$//')

        # Skip empty lines or lines that are comments
        if [ -z "$job" ] || [[ "$job" =~ ^# ]]; then
            continue
        fi

        # Check if the exact job definition already exists in the system's crontab
        if echo "$CURRENT_CRONS" | grep -Fq -- "$job"; then
            echo "✔️ Job already exists, skipping:"
            echo "  $job"
        else
            echo "✨ Adding new job:"
            echo "  $job"
            # Add the new job to the system's crontab
            (crontab -l 2>/dev/null; echo "$job") | crontab -
            NEW_CRONS_ADDED=true
        fi
    done < "$FILE"
    echo ""
done

if [ "$NEW_CRONS_ADDED" = true ]; then
    echo "✅ Successfully added new cron job(s)."
else
    echo "👍 All required cron jobs were already installed. No changes made."
fi

echo "--- Current Cron Jobs ---"
crontab -l
