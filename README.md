# ACEest Fitness & Gym DevOps Pipeline

Assignment 2 extends the Assignment 1 Flask app and its GitHub Actions checks.
Jenkins is the delivery pipeline. It tests the commit in Docker, waits for
SonarQube, publishes a versioned Docker Hub image, and deploys its immutable
digest to Kubernetes. The `legacy_versions/` directory preserves the supplied
desktop examples for reference.

## Run or test the application

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
python app.py
```

Open http://127.0.0.1:5000 for the dashboard. The original JSON routes are
`/programs`, `POST /clients` and `GET /clients/<name>`. `/healthz` checks the
server, `/readyz` checks access to the SQLite schema, and `/version` reports
the release version and commit baked into the image.

```bash
docker build --target test -t aceest-test .
docker run --rm aceest-test
docker build --target runtime -t aceest-local .
docker run --rm -p 127.0.0.1:5000:5000 aceest-local
```

## Prepare the delivery lab

Use a dedicated Linux host with Docker Engine, Minikube, kubectl, Helm,
Python 3, a Jenkins LTS instance, and SonarQube Community Build. Keep the
Jenkins and SonarQube interfaces private. The Jenkins agent needs access to
Docker and to the authorized Minikube context. Provision the cluster once:

```bash
minikube start --driver=docker --container-runtime=containerd
export ACEEST_CONTEXT=minikube
bash ci/bootstrap-cluster.sh
```

The bootstrap installs Envoy Gateway and creates the app namespace, services,
storage and routes. The app uses a local SQLite volume shared by pods on one
node. Use a network database if you change this to a multi-node deployment.
The public Gateway exposes the dashboard, programs and read-only release
observations. Client records are accessible through the internal app service.

For the single-host Linux lab, the supplied Compose file runs SonarQube and
PostgreSQL. After applying the Linux host requirements for SonarQube, run
`bash lab/start-quality.sh`. It generates and stores the database password in
the ignored `.local/` directory. Complete SonarQube's initial admin setup.
For a local Jenkins LTS WAR install, run Jenkins on the same Linux host at
`127.0.0.1:8081` so SonarQube can reach the webhook. For example, with the
official Jenkins LTS WAR and its supported Java version installed:

```bash
export JENKINS_HOME="$HOME/.jenkins-aceest"
java -jar /path/to/jenkins.war --httpListenAddress=127.0.0.1 --httpPort=8081
```

## Configure Jenkins

1. Install Pipeline, Git, Credentials Binding, JUnit, Timestamper and
   SonarQube Scanner for Jenkins. Label the dedicated Linux agent
   `aceest-linux`. Set `ACEEST_CONTEXT` and `ACEEST_REGISTRY_IMAGE` on it,
   using the approved cluster context and the student's Docker Hub
   `namespace/repository`. The app image repository must be readable by
   the cluster. Use a public demo image or configure registry pull credentials.
2. Add a Jenkins username/password credential named `aceest-dockerhub`,
   using the Docker Hub username and a token with the required repository
   permissions. Add the SonarQube token as a secret-text credential.
3. Under Manage Jenkins, configure a SonarQube server named
   `aceest-sonarqube` and a scanner installation named
   `aceest-sonar-scanner`. In SonarQube create the `aceest-fitness` project
   and configure its webhook to the reachable Jenkins URL ending in
   `/sonarqube-webhook/`. SonarQube must be able to reach Jenkins at this
   address, including from inside its container.
4. Set up a Pipeline job with **Pipeline script from SCM**, the GitHub
   repository, the trusted assignment branch, and `Jenkinsfile`. Run it
   once to initialize polling. Push a new commit to show the automatic run.
   In the job, `PUBLISH_AND_DEPLOY` defaults to true. Limit this job to the
   trusted branch because it uses registry and deployment credentials.
5. Keep each successful run's `release.txt`, digest, JUnit XML, coverage
   XML, quality gate status and deployment log. Increment `VERSION` for a
   second release. Tag the corresponding Git commits and keep both Docker
   image digests. Images use the version, short commit and Jenkins run number.

## Demonstrate release strategies

Keep the Gateway reachable for the test. With a local Minikube cluster,
forward the gateway Service after installing it:

```bash
kubectl -n envoy-gateway-system get svc -l gateway.envoyproxy.io/owning-gateway-name=aceest
kubectl -n envoy-gateway-system port-forward svc/<gateway-service-name> 8080:80
```

In a second terminal:

```bash
mkdir -p evidence
set -o pipefail
python3 ci/demo.py --context minikube --url http://127.0.0.1:8080 \
  --stable-image '<repo>@sha256:<digest-from-first-release>' --stable-version 1.1.0 \
  --candidate-image '<repo>@sha256:<digest-from-second-release>' --candidate-version 1.2.0 \
  | tee evidence/deployment-strategies.txt
```

| Strategy | Evidence |
| --- | --- |
| Rolling update | `/version` traffic samples while ready pods change, plus an intentional readiness failure and successful rollback. |
| Blue-green | One route switches to the ready candidate and then back to stable while availability is sampled. |
| Canary | The route assigns weight 90 to stable and 10 to the candidate. The script reports observed counts from 120 requests. |
| A/B | Send the `X-ACEest-Cohort: B` header for B. Cohort A uses the stable backend. |
| Shadow | Only the stable backend serves the response. Both versions log the same synthetic request ID. |

The local port-forward URL is intended for a live local demonstration. A
remote submission needs a separately reachable app endpoint and a check from
outside the hosting machine. Keep the original evidence for the actual runs.
