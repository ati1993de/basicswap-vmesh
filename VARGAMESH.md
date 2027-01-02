# VargaMesh support for BasicSwap

This fork adds VargaMesh (VMESH) support to BasicSwap.

VargaMesh is a Bitcoin-Core-derived UTXO blockchain using SHA-256d and
native SegWit.

Project website:

https://vargamesh.com

VargaMesh Core source:

https://github.com/ati1993de/vargamesh-core

## Architecture

VMESH support is designed for peer-to-peer, non-custodial atomic swaps.

The software does not require custody of user funds.

Users operate their own wallets and retain their own private keys.

Offers are exchanged using BasicSwap's decentralized messaging system.

## BTC and BCH pairs

See the [native atomic swap test workflow](.github/workflows/vmesh-swaps.yml)
and [reproduction instructions](README.md#native-btc-and-bch-swap-verification).
BTC/VMESH uses native SegWit adaptor signatures; BCH/VMESH uses the existing
Bitcoin Cash covenant path when BCH is chain A, and native BCH P2PKH with
FORKID when BCH is chain B. Both directions must pass independent native and
full distributed regtest gates. Experimental only; no mainnet readiness claim.

## Mainnet

VargaMesh mainnet:

- P2P: 29666
- RPC default: 29667
- Bech32 HRP: vm

Genesis block:

00000000b0c55c00c13e2ee67b54fe33c327c8806f8da5050cfa47095d182d9a

## Important

Never copy production RPC credentials, wallet files, private keys,
mnemonics or BasicSwap runtime data into this repository.

This repository contains software only.
