#!/bin/bash

# Update components
gcloud components update
# Install gke-gcloud-auth-plugin components
gcloud components install gke-gcloud-auth-plugin
# Should be OK
gke-gcloud-auth-plugin --version
