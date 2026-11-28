# Image label scan

This offline tool checks a fixed list of host-steering keys using exact, case-sensitive names. A clean result does not mean an image is safe. This is not a vulnerability or malware scanner. It reads saved JSON only; it does not pull or run an image, contact a service, or execute input.

From this directory, run:

```sh
python3 -B -m image_label_scan.cli samples/inspect-clean.json
```

Replace the sample path with a saved image JSON file. Exit 0 means no findings, 1 means findings, and 2 means an input or usage error. Input is limited to 1,048,576 bytes. Duplicate JSON keys, `NaN` and deeply nested input are rejected on purpose.

The four detected shapes, in order, are:

- An inspect array: a nonempty array where every item is an object with an object `Config`. It reads each item's `Config.Labels` and `Annotations`, but not its top-level `Labels`.
- An OCI index: an object with `manifests` and no `layers`. It reads top-level and manifest-entry `annotations`.
- An OCI manifest: an object with `layers` and no `manifests`. It reads top-level, config descriptor, and layer `annotations`.
- An OCI config: an object with `config` and neither `manifests` nor `layers`. It reads `config.Labels`.

Missing or null maps are skipped. Maps must otherwise be objects with string values. The checkpoint rule looks for `io.podman.annotations.checkpoint.runtime.name` in any collected map. The auto-update rule looks for `io.containers.autoupdate`, `io.containers.autoupdate.authfile`, and `PODMAN_SYSTEMD_UNIT` in any collected map. The Compose rule looks only at annotation maps for `com.docker.compose.file` and `com.docker.compose.envfile`; it flags empty values, `.` or `..`, or values containing a slash, backslash, or NUL.

Podman v5.8.10 / v6.2.0 and later ignore auto-update labels from images. Podman v5.8.8 / v6.1.3 and later removed checkpoint-image runs. Findings matter most on older hosts and as a sign of a hostile image. Whether `podman image inspect` shows manifest annotations for every transport was not checked. Other labels consumed by host tools, for example `podman container runlabel`, were not reviewed.

The samples are synthetic only, with fake image names, fake digests, and `example.invalid`. The tool was written from the Goal's plain statement of the rules, with no code copied from Podman, Compose, or the image-spec.

Sources: [Podman GHSA-2cvf-wqm6-wr9g](https://github.com/containers/podman/security/advisories/GHSA-2cvf-wqm6-wr9g), [Podman GHSA-55rm-rwr7-q2wr](https://github.com/containers/podman/security/advisories/GHSA-55rm-rwr7-q2wr), [Docker Compose GHSA-gv8h-7v7w-r22q](https://github.com/docker/compose/security/advisories/GHSA-gv8h-7v7w-r22q), and the [OCI image-spec](https://github.com/opencontainers/image-spec).
