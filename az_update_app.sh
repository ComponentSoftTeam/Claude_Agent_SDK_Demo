#! /usr/bin/bash

# Rebuild in ACR
az acr build \
  --registry "$ACR_NAME" \
  --image "$IMAGE_NAME:$IMAGE_TAG" \
  .

# Update the container app to pull the new image
# IMPORTANT: Always use --revision-suffix with a unique value — same image tag
# won't trigger a new revision otherwise.
az containerapp update \
  --name "$CONTAINER_APP_NAME" \
  --resource-group "$RESOURCE_GROUP" \
  --image "$ACR_LOGIN_SERVER/$IMAGE_NAME:$IMAGE_TAG" \
  --revision-suffix "deploy$(date +%s)"

