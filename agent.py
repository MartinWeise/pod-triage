import os
from kubernetes import client, config
from kubernetes.client.rest import ApiException
from subprocess import check_output, CalledProcessError
import yaml
import tools.k8s as k8s

# Load kubeconfig
config.load_kube_config(config_file='agent.kubeconfig')

# Define the Kubernetes API client
api_instance = client.CoreV1Api()

# List pods in namespace demo
list_pods = k8s.list_namespaced_pod(namespace='demo')
print(f'List of pods in namespace demo: {list_pods.items}')

# Describe a pod
pod_name = 'example-pod'  # Replace with actual pod name
pod_description = k8s.read_namespaced_pod_status(pod_name, namespace='demo')
print(f'Description of pod {pod_name}: {pod_description}')

# Read logs of a pod
log_pod = 'example-pod'  # Replace with actual pod name
log_output = k8s.read_namespaced_pod_log(log_pod, namespace='demo')
print(f'Logs for pod {log_pod}: {log_output}')

# Read events in namespace demo
events = k8s.list_namespaced_event(namespace='demo')
print(f'Events in namespace demo: {events.items}')