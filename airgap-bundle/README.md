# Air-Gapped Offline Cell Delivery Bundle (`airgap-bundle/`)

Deterministic, zero-internet supply-chain delivery kit for importing **Cosign-signed OCI container images, Cosign-signed OCI Helm charts, and Mode B Cosign-signed cell config OCI artifacts** into private on-premises registries (Harbor, Nexus, Artifactory) **without stripping Integrena KMS signatures or changing immutable digests**.

## Why `cosign save` / `cosign load` (Never Raw `helm push *.tgz`)
Flux `OCIRepository.spec.verify.provider: cosign` and Kyverno `verifyImages` both verify OCI `.sig` signature artifacts offline against the pinned `cosign.pub` key. Re-running `helm push *.tgz` creates a brand-new unsigned OCI manifest inside Harbor, causing fail-closed rejection. Using `cosign save` and `cosign load` preserves the exact OCI digest and original KMS signature byte-for-byte across the air-gap boundary.

## Directory Layout
- `scripts/build-bundle.sh` — Packages signed OCI images, signed OCI Helm charts, optional Mode B signed OCI config artifact (`flux push artifact` output), CycloneDX SBOMs, NUL-safe `SHA256SUMS`, and detached `SHA256SUMS.sig`.
- `scripts/verify-signatures.sh` — Offline verification of `SHA256SUMS.sig` (`cosign verify-blob --key cosign.pub`) and `sha256sum -c SHA256SUMS` before registry import.
- `scripts/import-to-private-registry.sh` — Verifies bundle integrity and restores every signed OCI image, Helm chart, and Mode B config artifact into the private registry via `cosign load`.
- `manifests/images.txt.example` — Canonical list of cell, observability, Flux CD v2, Headlamp + offline Flux plugin, and L3 add-on OCI images.

## End-to-End Air-Gap Operator Workflow
1. **Connected Build Bastion (Integrena Release / Staging):**
   ```bash
   ./airgap-bundle/scripts/build-bundle.sh \
     --images-file airgap-bundle/manifests/images.txt.example \
     --oci-charts-file ./charts-oci.txt \
     --config-artifact-ref ghcr.io/integrena/config/cell-prod:0.3.0 \
     --output-dir ./dist/airgap-cell-0.3.0 \
     --cosign-key awskms:///alias/integrena-release-signer
   ```
2. **Transfer via Customer-Approved Media** into the air-gapped data center alongside `cosign.pub`.
3. **Inside Air-Gapped Utility Site (Zero Internet):**
   ```bash
   ./airgap-bundle/scripts/import-to-private-registry.sh \
     --bundle-dir ./airgap-cell-0.3.0 \
     --target-registry registry.internal.cell.local/integrena \
     --cosign-pub ./cosign.pub
   ```
4. **Flux Reconciles Offline:** Flux `source-controller` pulls the signed `OCIRepository` artifacts from `registry.internal.cell.local/integrena`, verifies KMS signatures offline against Secret `integrena-cosign-pub`, and rolls out via native Helm SDK (`helm-controller`).
