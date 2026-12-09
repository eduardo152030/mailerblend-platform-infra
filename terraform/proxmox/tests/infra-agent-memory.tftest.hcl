variables {
  proxmox_endpoint  = "https://pve:8006/"
  proxmox_api_token = "root@pam!token=TEST"
  node_name         = "pve"
}

mock_provider "proxmox" {}

run "infra_agent_memory_plan" {
  command = plan

  plan_options {
    target = [proxmox_virtual_environment_container.svc["infra-agent-memory"]]
  }

  assert {
    condition     = proxmox_virtual_environment_container.svc["infra-agent-memory"].vm_id == 640
    error_message = "CT640 infra-agent-memory must be planned with VMID 640"
  }
}
