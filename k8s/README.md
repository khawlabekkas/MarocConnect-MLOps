# Déploiement Kubernetes local (kind)

Prérequis : Docker Desktop, [kind](https://kind.sigs.k8s.io/) et `kubectl`.

## 1. Créer le cluster

```bash
kind create cluster --name marocconnect --config k8s/kind-config.yaml
```

## 2. Construire les images et les charger dans kind

```bash
docker build -t marocconnect-backend:latest -f backend/Dockerfile .
docker build -t marocconnect-frontend:latest frontend
kind load docker-image marocconnect-backend:latest marocconnect-frontend:latest --name marocconnect
```

## 3. Déployer

```bash
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/postgres.yaml -f k8s/backend.yaml -f k8s/frontend.yaml
kubectl -n marocconnect get pods -w        # attendre que tous les pods soient Running / Ready
```

| Service | URL |
|---|---|
| Interface React | http://localhost:8080 |
| API + Swagger | http://localhost:8000/docs |

## 4. Démonstration (soutenance)

```bash
kubectl -n marocconnect get pods,svc,hpa                 # état du déploiement
kubectl -n marocconnect describe deploy backend          # sondes startup / readiness / liveness
kubectl -n marocconnect logs deploy/backend --tail=50    # logs de l'API
kubectl -n marocconnect scale deploy backend --replicas=4  # mise à l'échelle manuelle
kubectl -n marocconnect delete pod -l app=backend --wait=false  # auto-réparation : les pods sont recréés
```

**Mise à l'échelle automatique (HPA)** : le HPA `backend` garde entre 2 et 5 réplicas selon le CPU (cible 70 %).
Il a besoin de `metrics-server`, absent par défaut dans kind :

```bash
kubectl apply -f https://github.com/kubernetes-sigs/metrics-server/releases/latest/download/components.yaml
kubectl -n kube-system patch deploy metrics-server --type=json \
  -p='[{"op":"add","path":"/spec/template/spec/containers/0/args/-","value":"--kubelet-insecure-tls"}]'
```

## 5. Nettoyer

```bash
kind delete cluster --name marocconnect
```

## Remarques

- Les données DVC et le registre MLflow ne sont pas embarqués dans l'image : l'API sert les rapports versionnés de M2 (`serving_source: report`), comme indiqué dans `/api/health`.
- Le mot de passe de `postgres-secret` est une valeur de démonstration, à changer hors démo locale.
