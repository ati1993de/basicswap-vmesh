# BasicSwap with VargaMesh (VMESH)

This repository is a VargaMesh-enabled fork of BasicSwap.

It adds support for **VargaMesh (VMESH)** to BasicSwap for peer-to-peer,
non-custodial atomic swaps.

## VargaMesh

- Symbol: `VMESH`
- Consensus: SHA-256d
- Architecture: Bitcoin-Core-derived UTXO blockchain
- Native SegWit
- Mainnet P2P: `29666`
- Mainnet RPC: `29667`
- Bech32 HRP: `vm`

VargaMesh website:

https://vargamesh.com

VargaMesh Core:

https://github.com/ati1993de/vargamesh-core

## BasicSwap integration

The integration includes:

- VMESH chain parameters
- VMESH RPC interface
- VMESH wallet support
- VMESH/BTC and VMESH/BCH atomic-swap transaction adapters (native regtest proof; see below)
- VMESH/PART adapter integration (not independently validated by the new pair tests)
- BasicSwap order-book integration
- manual VMESH exchange-rate entry
- VMESH wallet balance support for modern Bitcoin-Core-derived RPC
- VMESH coin artwork

VargaMesh Core is currently expected to be provided separately.

Automatic VMESH Core downloading and signature retrieval are intentionally
not enabled yet.

## Native BTC and BCH swap verification

**Experimental. Do not use real funds based on these tests alone.** The
VargaMesh fork reuses BasicSwap's actual Bitcoin SegWit adaptor transaction
implementation and existing Bitcoin Cash P2SH32/`OP_CHECKDATASIG` covenant
implementation. No new BCH consensus or signature scheme is introduced.

The `VargaMesh native atomic swap regtest` workflow independently verifies all
four directions (BTC→VMESH, VMESH→BTC, BCH→VMESH and VMESH→BCH) against pinned
Linux x86_64 release binaries: Bitcoin Core 29.4, BCHN 29.1.0, VargaMesh Core
0.3.3, and Particl Core 27.2.5.0 for the messaging/offer harness. The separate
native transaction tests confirm actual locked and claimed transactions,
recovery of the adaptor secret from a native confirmed transaction, rejected
invalid claims, and enforcement of relative refund timelocks. BCH tests also
check the covenant destination and fee constraints and native FORKID signing.

The existing full BasicSwap offer, bid, acceptance, recovery and destination
suite runs in a separate fresh regtest fixture for each direction. These
checks are distinct from the native transaction tests: the full messaging,
wallet, state-machine and Selenium CI results must all be green before
considering an experimental release. No mainnet swap or production readiness
is established by regtest. Independent security review is still required.

To reproduce just the native transaction tests locally after installing the
hash-pinned Python dependencies, supply the exact official executables from
the workflow (the script rejects mismatching executable digests):

```sh
python -m pip install -r requirements.txt --require-hashes
python -m pip install .
python tests/basicswap/native_vmesh_regtest.py \
  --btc-bin /path/to/bitcoin-29.4/bin/bitcoind \
  --bch-bin /path/to/bitcoin-cash-node-29.1.0/bin/bitcoind \
  --vmesh-bin /path/to/vargamesh-core-0.3.3-linux-x86_64/bin/vargameshd
```

This test creates fresh temporary data directories and disposable regtest
wallets, uses loopback RPC with fresh cookies, and disables external peers.
Never pass production data directories, wallets or credentials.

## Non-custodial design

BasicSwap is designed for peer-to-peer atomic swaps.

Users retain control of their own private keys and wallets.

This repository does not contain production wallets, wallet seeds,
private keys, RPC credentials or server configuration.

## Security

Never commit:

- seed phrases
- private keys
- WIF keys
- extended private keys
- RPC passwords
- wallet files
- authentication cookies
- production configuration files

See [SECURITY.md](SECURITY.md).

## VargaMesh integration details

See [VARGAMESH.md](VARGAMESH.md).

## Upstream BasicSwap

This project is based on BasicSwap:

https://github.com/basicswap/basicswap

The original upstream README is preserved as:

[README.upstream.md](README.upstream.md)

## License

This project retains the upstream BasicSwap license.

See [LICENSE](LICENSE).

---

VargaMesh project:

https://vargamesh.com
