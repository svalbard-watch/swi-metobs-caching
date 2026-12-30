#!/bin/bash
# Refresh the station configuration before each run. Started by run-cron (swi-cron-base) as
# SWI_CRON_PRE_COMMAND, so a failure here aborts the run; a failed `git pull` is tolerated
# because the configuration already on disk is still usable.

REPO_URL="https://github.com/svalbard-watch/swi-metobs-station-configuration.git"
FOLDER_NAME="config"
OTHER_CONFIG="${SWI_STATION_CONFIG_COPY:-/swi/data/__swi-config__}"

# The folder can be an empty mount (a tmpfs, when the root filesystem is read-only), so look for
# the repository in it, not for the folder. Such a mount belongs to root, and git only works in
# another user's folder when it is named as safe.
if [ -d "$FOLDER_NAME/.git" ]; then
    echo "Folder '$FOLDER_NAME' has the configuration. Pulling the latest changes..."
    git -c safe.directory="$PWD/$FOLDER_NAME" -C "$FOLDER_NAME" pull origin main \
        || echo "git pull failed; continuing with the configuration on disk"
else
    echo "Folder '$FOLDER_NAME' has no configuration yet. Cloning the repository..."
    git clone "$REPO_URL" "$FOLDER_NAME" || exit 1
fi

if [ ! -d "$OTHER_CONFIG" ]; then
    echo "Creating directory '$OTHER_CONFIG'..."
    mkdir -p "$OTHER_CONFIG" || exit 1
fi

echo "Copying files from '$FOLDER_NAME' to '$OTHER_CONFIG' (overwriting existing files)..."
cp -rf "$FOLDER_NAME"/* "$OTHER_CONFIG/" || exit 1
