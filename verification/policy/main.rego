package main

import rego.v1

encode_violation(rule, resource) := json.marshal({"rule": rule, "resource": resource})

resource_id(resource) := concat("/", [group, resource.kind, object.get(resource.metadata, "namespace", ""), resource.metadata.name]) if {
    parts := split(resource.apiVersion, "/")
    group := trim_suffix(resource.apiVersion, concat("", ["/", parts[count(parts)-1]]))
    count(parts) > 1
}
resource_id(resource) := concat("/", ["", resource.kind, object.get(resource.metadata, "namespace", ""), resource.metadata.name]) if {
    not contains(resource.apiVersion, "/")
}

deny contains encode_violation("automated-sync", resource_id(app)) if {
    some app in input.applications
    object.get(object.get(app.spec, "syncPolicy", {}), "automated", null) != null
    not approved_auto_sync(app)
}

# Explicit operator exceptions: Herdr plus the four apps approved for
# automated sync. All forbid pruning, self-healing and empty sync.
auto_sync_config := {"enabled": true, "prune": false, "selfHeal": false, "allowEmpty": false}
git_repo := "https://github.com/benkim0414/homelab.git"

approved_auto_sync(app) if approved_herdr_auto_sync(app)
approved_auto_sync(app) if approved_app_auto_sync(app)

# Herdr only, with no pruning/self-healing/empty sync.
approved_herdr_auto_sync(app) if {
    app.metadata.name == "herdr"
    app.metadata.namespace == "argocd"
    app.spec.project == "default"
    app.spec.source.repoURL == "https://github.com/benkim0414/homelab.git"
    app.spec.source.targetRevision == "main"
    app.spec.source.path == "herdr"
    app.spec.destination == {"server": "https://kubernetes.default.svc", "namespace": "herdr"}
    app.spec.syncPolicy.automated == {"enabled": true, "prune": false, "selfHeal": false, "allowEmpty": false}
}

approved_app_identity(app, name, project, namespace) if {
    app.metadata.name == name
    app.metadata.namespace == "argocd"
    app.spec.project == project
    app.spec.destination == {"server": "https://kubernetes.default.svc", "namespace": namespace}
    app.spec.syncPolicy.automated == auto_sync_config
}

approved_repo_source(source) if {
    source == {"repoURL": git_repo, "targetRevision": "main", "ref": "repo"}
}

approved_app_auto_sync(app) if {
    approved_app_identity(app, "immich", "default", "immich")
    count(app.spec.sources) == 3
    app.spec.sources[0].repoURL == "ghcr.io/immich-app/immich-charts"
    app.spec.sources[0].chart == "immich"
    approved_repo_source(app.spec.sources[1])
    app.spec.sources[2].repoURL == git_repo
    app.spec.sources[2].targetRevision == "main"
    app.spec.sources[2].path == "immich"
}

approved_app_auto_sync(app) if {
    approved_app_identity(app, "longhorn", "infrastructure", "longhorn-system")
    count(app.spec.sources) == 3
    app.spec.sources[0].repoURL == "https://charts.longhorn.io"
    app.spec.sources[0].chart == "longhorn"
    approved_repo_source(app.spec.sources[1])
    app.spec.sources[2].repoURL == git_repo
    app.spec.sources[2].targetRevision == "main"
    app.spec.sources[2].path == "longhorn"
}

approved_app_auto_sync(app) if {
    approved_app_identity(app, "tailscale", "infrastructure", "tailscale")
    count(app.spec.sources) == 2
    app.spec.sources[0].repoURL == "https://pkgs.tailscale.com/helmcharts"
    app.spec.sources[0].chart == "tailscale-operator"
    approved_repo_source(app.spec.sources[1])
}

deny contains encode_violation("unsafe-sync", resource_id(app)) if {
    some app in input.applications
    some option in object.get(object.get(app.spec, "syncPolicy", {}), "syncOptions", [])
    option in {"Force=true", "Replace=true", "Prune=true"}
}

deny contains encode_violation("unsafe-sync", resource_id(resource)) if {
    some resource in input.resources
    options := object.get(object.get(resource.metadata, "annotations", {}), "argocd.argoproj.io/sync-options", "")
    some option in split(options, ",")
    trim_space(option) in {"Force=true", "Replace=true", "Prune=true"}
}

deny contains encode_violation("committed-secret", resource_id(resource)) if {
    some resource in input.committed
    resource.kind == "Secret"
    some field in {"data", "stringData"}
    count(object.get(resource, field, {})) > 0
}

expected_ignores := [
    {"kind": "Secret", "name": "kube-prometheus-stack-grafana", "jsonPointers": ["/data/admin-password", "/data/admin-user"]},
    {"group": "apps", "kind": "Deployment", "name": "kube-prometheus-stack-grafana", "jsonPointers": ["/spec/template/metadata/annotations/checksum~1secret"]}
]

deny contains encode_violation("monitoring-ignore", resource_id(app)) if {
    some app in input.applications
    app.metadata.name == "kube-prometheus-stack"
    object.get(app.spec, "ignoreDifferences", []) != expected_ignores
}

deny contains encode_violation("monitoring-ignore", resource_id(app)) if {
    some app in input.applications
    app.metadata.name == "kube-prometheus-stack"
    not "RespectIgnoreDifferences=true" in app.spec.syncPolicy.syncOptions
}

deny contains encode_violation("tailscale-release", resource_id(app)) if {
    some app in input.applications
    app.metadata.name == "tailscale"
    some source in app.spec.sources
    source.chart == "tailscale-operator"
    object.get(object.get(source, "helm", {}), "releaseName", "") != "tailscale-operator"
}
