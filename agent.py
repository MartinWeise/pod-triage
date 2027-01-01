import os
import subprocess
import yaml
from kubernetes import client, config

# Load kubeconfig
config.load_kube_config(config_file='agent.kubeconfig')

# Helper function to run shell commands
def run_shell(command):
    result = subprocess.run(command, shell=True, capture_output=True, text=True)
    if result.returncode != 0:
        raise Exception(f'Command failed: {result.stderr}')
    return result.stdout

# List pods in namespace demo
def list_pods():
    api_instance = client.CoreV1Api()
    pods = api_instance.list_namespaced_pod(namespace='demo')
    return [pod.metadata.name for pod in pods.items]

# Describe a pod by name
def describe_pod(name):
    api_instance = client.CoreV1Api()
    pod = api_instance.read_namespaced_pod(name=name, namespace='demo')
    return pod

# Read logs of a pod by name
def read_pod_logs(name):
    command = f'kubectl -n demo logs {name}'
    return run_shell(command)

# Read events in namespace demo
def read_pod_events(name):
    command = f'kubectl -n demo get events --field-selector involvedObject.name={name}'
    return run_shell(command)

# List pods
pods = list_pods()
print('List of pods:', pods)

# Select a pod to describe
selected_pod = 'demo-7d4c764f7f-82rl6'       # replace with actual pod name
pod_description = describe_pod(selected_pod)
print('Pod description:', pod_description)

# Read logs of the selected pod
pod_logs = read_pod_logs(selected_pod)
print('Pod logs:', pod_logs)

# Read events of the selected pod
pod_events = read_pod_events(selected_pod)
print('Pod events:', pod_events)
