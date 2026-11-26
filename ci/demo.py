"""Exercise and record live Kubernetes release behavior."""

import argparse
import json
import re
import subprocess
import threading
import time
from collections import Counter
from urllib.error import URLError
from urllib.request import Request, urlopen
from uuid import uuid4


class Demo:
    def __init__(self, args):
        self.args = args
        self.base_url = args.url.rstrip("/")

    def kubectl(self, *args, data=None, check=True):
        command = ["kubectl", "--context", self.args.context, "-n", "aceest", *args]
        result = subprocess.run(
            command, input=data, capture_output=True, text=True, timeout=190, check=False
        )
        if check and result.returncode:
            raise RuntimeError(f"kubectl {' '.join(args)}: {result.stderr.strip()}")
        return result

    def version(self, path, headers=None):
        request = Request(self.base_url + path, headers=headers or {})
        with urlopen(request, timeout=4) as response:
            return json.load(response)["version"]

    def until_version(self, path, version, timeout=35):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                if self.version(path) == version:
                    return
            except (URLError, TimeoutError):
                pass
            time.sleep(0.5)
        raise RuntimeError(f"{path} did not serve {version}")

    def rollout(self, name, seconds=150, check=True):
        return self.kubectl(
            "rollout", "status", f"deployment/{name}", f"--timeout={seconds}s", check=check
        )

    def install_variant(self, name, image):
        result = self.kubectl(
            "set", "image", "--local", "-f", "k8s/rolling.yaml", f"app={image}", "-o", "json"
        )
        workload = json.loads(result.stdout)
        workload["metadata"]["name"] = f"aceest-{name}"
        selector = workload["spec"]["selector"]["matchLabels"]
        labels = workload["spec"]["template"]["metadata"]["labels"]
        selector["app.kubernetes.io/component"] = name
        labels["app.kubernetes.io/component"] = name
        self.kubectl("apply", "-f", "-", data=json.dumps(workload))

    def route_blue_green(self, name):
        self.patch(
            "httproute/blue-green",
            [{"op": "replace", "path": "/spec/rules/0/backendRefs/0/name", "value": f"aceest-{name}"}],
        )

    def patch(self, resource, updates):
        self.kubectl("patch", resource, "--type=json", "-p", json.dumps(updates))

    def monitor(self, path, work):
        samples = Counter()
        errors = []
        stop = threading.Event()
        started = threading.Event()

        def sample():
            while not stop.is_set():
                try:
                    samples[self.version(path)] += 1
                except (OSError, ValueError, KeyError) as error:
                    errors.append(str(error))
                finally:
                    started.set()
                stop.wait(0.15)

        thread = threading.Thread(target=sample, daemon=True)
        thread.start()
        started.wait(5)
        try:
            work()
        finally:
            stop.set()
            thread.join()
            print(f"Availability {path}: {dict(samples)}, errors={len(errors)}", flush=True)
        if not samples or errors:
            raise RuntimeError(f"Availability checks failed: {errors[:3]}")

    def rolling(self):
        path = "/version"
        name = "aceest-rolling"
        self.kubectl("set", "image", f"deployment/{name}", f"app={self.args.stable_image}")
        self.rollout(name)
        self.until_version(path, self.args.stable_version)

        def update():
            self.kubectl("set", "image", f"deployment/{name}", f"app={self.args.candidate_image}")
            print(self.rollout(name).stdout.strip(), flush=True)
            self.until_version(path, self.args.candidate_version)

        self.monitor(path, update)
        probe_path = "/spec/template/spec/containers/0/readinessProbe/httpGet/path"

        def rollback():
            self.patch(f"deployment/{name}", [
                {"op": "replace", "path": probe_path, "value": "/intentional-demo-failure"}
            ])
            try:
                failed = self.rollout(name, seconds=20, check=False)
                if failed.returncode == 0 or "timed out" not in failed.stderr.lower():
                    raise RuntimeError(f"Expected a rollout timeout, observed {failed.stderr!r}")
                print("Intentional readiness failure: " + failed.stderr.strip(), flush=True)
                self.until_version(path, self.args.candidate_version)
            finally:
                self.patch(f"deployment/{name}", [
                    {"op": "replace", "path": probe_path, "value": "/readyz"}
                ])
                self.rollout(name)
                self.until_version(path, self.args.candidate_version)
            print("Rollback restored the last ready pod template", flush=True)

        self.monitor(path, rollback)

    def blue_green(self):
        path = "/blue-green/version"
        self.route_blue_green("stable")
        self.until_version(path, self.args.stable_version)

        def switch():
            try:
                self.route_blue_green("candidate")
                self.until_version(path, self.args.candidate_version)
                print(f"Blue-green switched to {self.args.candidate_version}", flush=True)
            finally:
                self.route_blue_green("stable")
                self.until_version(path, self.args.stable_version)
            print(f"Blue-green switched back to {self.args.stable_version}", flush=True)

        self.monitor(path, switch)

    def canary_and_ab(self):
        counts = Counter(self.version("/canary/version") for _ in range(120))
        if set(counts) != {self.args.stable_version, self.args.candidate_version}:
            raise RuntimeError(f"Canary did not observe both versions: {counts}")
        print(f"Canary: {dict(counts)} over 120 requests (configured 90:10)", flush=True)
        a = self.version("/ab/version", {"X-ACEest-Cohort": "A"})
        b = self.version("/ab/version", {"X-ACEest-Cohort": "B"})
        if (a, b) != (self.args.stable_version, self.args.candidate_version):
            raise RuntimeError(f"Unexpected cohorts: A={a}, B={b}")
        print(f"A/B observed: A={a}, B={b}", flush=True)

    def shadow(self):
        demo_id = uuid4().hex
        served = self.version(f"/shadow/version?demo_id={demo_id}")
        if served != self.args.stable_version:
            raise RuntimeError(f"Shadow returned {served} instead of stable")
        for _ in range(20):
            candidate = self.variant_logs("candidate")
            stable = self.variant_logs("stable")
            stable_line = f"ACEest shadow demo_id={demo_id} release={self.args.stable_version}"
            candidate_line = f"ACEest shadow demo_id={demo_id} release={self.args.candidate_version}"
            if stable_line in stable and candidate_line in candidate:
                print(f"Shadow response release={served}; backend log records:", flush=True)
                print(stable_line, candidate_line, sep="\n", flush=True)
                return
            time.sleep(0.5)
        raise RuntimeError(f"No correlated mirror logs for demo_id={demo_id}")

    def variant_logs(self, name):
        selector = f"app.kubernetes.io/name=aceest,app.kubernetes.io/component={name}"
        return self.kubectl("logs", "-l", selector, "--since=2m", "--tail=-1").stdout

    def run(self):
        self.install_variant("stable", self.args.stable_image)
        self.install_variant("candidate", self.args.candidate_image)
        self.rollout("aceest-stable")
        self.rollout("aceest-candidate")
        self.rolling()
        self.blue_green()
        self.canary_and_ab()
        self.shadow()
        print(f"Verified all five strategies at {self.base_url}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("context", "url", "stable-image", "candidate-image", "stable-version", "candidate-version"):
        parser.add_argument(f"--{field}", required=True)
    args = parser.parse_args()
    if args.stable_version == args.candidate_version or args.stable_image == args.candidate_image:
        parser.error("Use two distinct releases")
    for image in (args.stable_image, args.candidate_image):
        if not re.fullmatch(r"[\w./:-]+@sha256:[a-f0-9]{64}", image, flags=re.ASCII):
            parser.error("Use immutable repository@sha256 digests")
    Demo(args).run()


if __name__ == "__main__":
    main()
