#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Distributed under the MIT software license (see LICENSE).
"""Exercise actual BasicSwap transaction/adaptor interfaces on temporary native
BTC, BCHN and VMESH regtest nodes. This is not a full decentralized messaging,
order-book or UI test and must never be treated as mainnet readiness evidence.
"""

import argparse
import hashlib
import pathlib
import socket
import subprocess
import sys
import tempfile
import time
from basicswap.interface.btc.btc import BTCInterface
from basicswap.interface.vmesh.vmesh import VMESHInterface
from basicswap.interface.bch.bch import BCHInterface
from basicswap.protocols.xmr_swap_1 import XmrSwapInterface
from basicswap.util.logging import BSXLogger
from basicswap.rpc import callrpc
from basicswap.contrib.test_framework.script import CScript

# Only these independently verified release executables are allowed. Never point
# this test at a running node or an existing data directory.
EXPECTED_BINARY_SHA256 = {
    "btc-cli": "e3a53b15ecfda3b2ddc692d9a5aee4eacfcaea19c1070cb0f95e373a34ba518e",
    "bch-cli": "50bbaa5c851d83afcb774b789ac9dd1820214d2f126431d763b2c55b83747aa4",
    "vmesh-cli": "5a9238ebfdf53bf5e015da4afbb64f30128a08b43e6efbfdf0e18043ad9155ea",
    "part-cli": "645a8c9c4d04911a6d11e5e4afb9c280dca1604935fa9caeb0043fa950fdb613",
    "part": "dbe80c4b93f26ce60069cd5222ade22396d8cad2de31f7865a2624a695a12005",
    "btc": "f459a92c0dc3122d6a5c653d431331a3d7c0b0c01de21305b8ca9e5e64c1746f",
    "bch": "c56cd18435c50c2c621df6d8fb93567531209a081ecc2c7b044cd5a7b361e31e",
    "vmesh": "1cf312f98e8e75cc0af7471bb8b14bfc1da26b8d1cf3160e91593bf53a13274c",
}


def allocate_rpc_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def verify_binary(path, coin):
    path = pathlib.Path(path).resolve(strict=True)
    with path.open("rb") as fp:
        observed = hashlib.file_digest(fp, "sha256").hexdigest()
    if observed != EXPECTED_BINARY_SHA256[coin]:
        raise ValueError(f"Unexpected {coin} native binary SHA256")
    return path


class Fixture:
    def __init__(self, path, cls, port):
        self.path = path
        self.cls = cls
        self.port = port

    def __enter__(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="bsx-vmesh-regtest-")
        self.dir = pathlib.Path(self.tmp.name)
        self.log = (self.dir / "daemon.log").open("wb")
        self.proc = subprocess.Popen(
            [
                str(self.path),
                "-regtest",
                f"-datadir={self.dir}",
                "-connect=0",
                "-listen=0",
                "-dnsseed=0",
                "-server=1",
                "-txindex=1",
                "-fallbackfee=0.0002",
                f"-rpcport={self.port}",
                "-rpcbind=127.0.0.1",
            ],
            stdout=self.log,
            stderr=self.log,
        )
        try:
            for i in range(100):
                if self.proc.poll() is not None:
                    raise RuntimeError("Native core exited")
                try:
                    auth = (self.dir / "regtest/.cookie").read_text().strip()
                    info = callrpc(self.port, auth, "getblockchaininfo", [])
                    assert info["chain"] == "regtest" and info["blocks"] == 0
                    break
                except (FileNotFoundError, ValueError):
                    time.sleep(0.1)
            else:
                raise RuntimeError("Native core not ready")
            callrpc(self.port, auth, "createwallet", ["scratch"])
            self.ci = self.cls(
                dict(
                    rpcport=self.port,
                    rpcauth=auth,
                    wallet_name="scratch",
                    blocks_confirmed=1,
                    conf_target=2,
                    use_segwit=self.cls is not BCHInterface,
                    connection_type="rpc",
                    use_descriptors=self.cls is not BCHInterface,
                ),
                "regtest",
            )
            self.ci._log = BSXLogger(self.cls.__name__)
            self.ci._log.safe_logs = True
            self.addr = self.ci.getNewAddress(True)
            self.mine(120)
            return self
        except BaseException:
            self.__exit__(*sys.exc_info())
            raise

    def mine(self, n):
        assert len(self.ci.rpc("generatetoaddress", [n, self.addr])) == n

    def __exit__(self, *args):
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(15)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait()
        self.log.close()
        self.tmp.cleanup()


def can_accept(c, tx):
    return c.rpc("testmempoolaccept", [[tx.hex()]])[0]["allowed"]


def lock(c, amount, script, fee):
    tx = c.signTxWithWallet(c.fundSCLockTx(c.createSCLockTx(amount, script), fee))
    assert can_accept(c, tx)
    assert len(c.publishTx(tx)) == 64
    return tx


def test_swap(chain_a, chain_b):
    a, b = chain_a.ci, chain_b.ci
    name = f"{a.coin_name()} -> {b.coin_name()}"
    amount = 100000000
    fee = 20000
    k1, k2, kenc = [a.getNewRandomKey() for _ in range(3)]
    K1, K2, Kenc = [a.getPubkey(k) for k in (k1, k2, kenc)]
    script = XmrSwapInterface().genScriptLockTxScript(a, K1, K2)
    locktx = lock(a, amount, script, fee)
    chain_a.mine(1)
    blid, bln = b.publishBLockTx(b"", Kenc, amount, fee)
    chain_b.mine(1)
    spend = a.createSCLockSpendTx(
        locktx, script, a.decodeAddress(a.getNewAddress(True)), fee
    )
    esig = a.signTxOtVES(k1, Kenc, spend, 0, script, amount)
    assert a.verifyTxOtVES(spend, esig, K1, Kenc, 0, script, amount)
    assert not a.verifyTxOtVES(spend, esig, K1, Kenc, 0, script, amount + 1)
    sig = a.decryptOtVES(kenc, esig)
    sig2 = a.signTx(k2, spend, 0, script, amount)
    invalid = a.setTxSignature(spend, [b"", sig, sig, script])
    assert not can_accept(a, invalid)
    valid = a.setTxSignature(spend, [b"", sig, sig2, script])
    assert can_accept(a, valid)
    txid = a.publishTx(valid)
    chain_a.mine(1)
    native = a.rpc("getrawtransaction", [txid, True])
    w = native["vin"][0]["txinwitness"]
    recovered = a.recoverEncKey(esig, bytes.fromhex(w[1]), Kenc)
    assert recovered == kenc
    claim_b = b.spendBLockTx(
        blid, b.getNewAddress(True), b"", recovered, amount, fee, 0, lock_tx_vout=bln
    )
    chain_b.mine(1)
    native_b = b.rpc("getrawtransaction", [claim_b.hex(), True])
    assert native_b["confirmations"] >= 1
    if isinstance(b, BCHInterface):
        # BCH chain-B spends must use native P2PKH with SIGHASH_ALL|FORKID.
        pushes = list(CScript(bytes.fromhex(native_b["vin"][0]["scriptSig"]["hex"])))
        assert len(pushes) == 2 and pushes[0][-1] == 0x41
    assert a.rpc("getrawtransaction", [txid, True])["confirmations"] >= 1
    # Second independent lock aborted: test actual CSV enforcement, then exact refund spends.
    lt = lock(a, amount, script, fee)
    chain_a.mine(1)
    refund, rs, rv = a.createSCLockRefundTx(lt, script, K1, K2, 5, 5, fee)
    refund = a.setTxSignature(
        refund,
        [
            b"",
            a.signTx(k1, refund, 0, script, amount),
            a.signTx(k2, refund, 0, script, amount),
            script,
        ],
    )
    assert not can_accept(a, refund)
    chain_a.mine(6)
    assert can_accept(a, refund)
    rid = a.publishTx(refund)
    chain_a.mine(1)
    assert a.rpc("getrawtransaction", [rid, True])["confirmations"] >= 1
    rspt = a.createSCLockRefundSpendTx(
        refund, rs, a.decodeAddress(a.getNewAddress(True)), fee
    )
    rspt = a.setTxSignature(
        rspt,
        [b"", a.signTx(k1, rspt, 0, rs, rv), a.signTx(k2, rspt, 0, rs, rv), b"\1", rs],
    )
    assert can_accept(a, rspt)
    rpid = a.publishTx(rspt)
    chain_a.mine(1)
    assert a.rpc("getrawtransaction", [rpid, True])["confirmations"] >= 1
    print(
        name,
        ": native confirmed lock+claim on both chains, real witness key recovery, wrong amount/signature rejected, early refund rejected and mature refund confirmed PASS",
        flush=True,
    )


def test_bch_covenant(chain_a, chain_b):
    a, b = chain_a.ci, chain_b.ci
    amount = 100000000
    fee = 1000
    k1, k2, kenc = [a.getNewRandomKey() for _ in range(3)]
    K1, K2, Kenc = [a.getPubkey(k) for k in (k1, k2, kenc)]
    dst = a.getNewAddress()
    refund_addr = a.getNewAddress()
    other = a.getNewAddress()
    pi = XmrSwapInterface()
    rs = pi.genScriptLockTxScript(
        a,
        K1,
        K2,
        mining_fee=fee,
        out_1=a.addressToLockingBytecode(refund_addr),
        out_2=a.addressToLockingBytecode(dst),
        public_key=K2,
        timelock=7,
    )
    script = pi.genScriptLockTxScript(
        a,
        K1,
        K2,
        mining_fee=fee,
        out_1=a.addressToLockingBytecode(dst),
        out_2=a.scriptToP2SH32LockingBytecode(rs),
        public_key=K1,
        timelock=3,
    )
    lt = lock(a, amount, script, 20000)
    chain_a.mine(1)
    blid, bln = b.publishBLockTx(b"", Kenc, amount, 20000)
    chain_b.mine(1)
    spend = a.createSCLockSpendTx(lt, script, a.decodeAddress(dst), fee)
    esig = a.signTxOtVES(k1, Kenc, spend, 0, script, amount)
    assert a.verifyTxOtVES(spend, esig, K1, Kenc, 0, script, amount)
    sig = a.decryptOtVES(kenc, esig)
    wrong = a.createSCLockSpendTx(lt, script, a.decodeAddress(other), fee, ves=sig)
    assert not can_accept(a, wrong)
    wrong_fee = a.createSCLockSpendTx(
        lt, script, a.decodeAddress(dst), fee + 1, ves=sig
    )
    assert not can_accept(a, wrong_fee)
    valid = a.createSCLockSpendTx(lt, script, a.decodeAddress(dst), fee, ves=sig)
    assert can_accept(a, valid)
    txid = a.publishTx(valid)
    chain_a.mine(1)
    nraw = bytes.fromhex(a.rpc("getrawtransaction", [txid]))
    recovered = a.recoverEncKey(esig, a.extractLeaderSig(nraw), Kenc)
    assert recovered == kenc
    claim_b = b.spendBLockTx(
        blid, b.getNewAddress(True), b"", recovered, amount, 20000, 0, lock_tx_vout=bln
    )
    chain_b.mine(1)
    assert b.rpc("getrawtransaction", [claim_b.hex(), True])["confirmations"] >= 1
    assert a.rpc("getrawtransaction", [txid, True])["confirmations"] >= 1
    lt = lock(a, amount, script, 20000)
    chain_a.mine(1)
    rt, _, rv = a.createSCLockRefundTx(
        lt, script, K1, K2, 3, 7, fee, refund_lock_tx_script=rs, mining_fee=fee
    )
    assert not can_accept(a, rt)
    chain_a.mine(4)
    assert can_accept(a, rt)
    rid = a.publishTx(rt)
    chain_a.mine(1)
    assert a.rpc("getrawtransaction", [rid, True])["confirmations"] >= 1
    # Separate follower refund covenant enforces second (different) relative timelock.
    swipe = a.createSCLockRefundSpendToFTx(rt, rs, a.decodeAddress(dst), fee)
    assert not can_accept(a, swipe)
    chain_a.mine(8)
    assert can_accept(a, swipe)
    sid = a.publishTx(swipe)
    chain_a.mine(1)
    assert a.rpc("getrawtransaction", [sid, True])["confirmations"] >= 1
    print(
        "BCH -> VMESH: covenant P2SH32 claim, native output+fee enforcement, actual scriptSig adaptor key recovery, 3/7-block premature refunds rejected then confirmed PASS",
        flush=True,
    )


def main():
    if not __debug__:
        raise RuntimeError("Native assertions must remain enabled")
    parser = argparse.ArgumentParser(
        description="Native BasicSwap VMESH adapter and atomic-transaction regtest proof"
    )
    for coin in ("btc", "bch", "vmesh"):
        parser.add_argument(
            f"--{coin}-bin",
            required=True,
            help="Exact verified official Linux x86_64 daemon executable",
        )
    args = parser.parse_args()
    btc_path = verify_binary(args.btc_bin, "btc")
    bch_path = verify_binary(args.bch_bin, "bch")
    vm_path = verify_binary(args.vmesh_bin, "vmesh")
    with (
        Fixture(btc_path, BTCInterface, allocate_rpc_port()) as btc,
        Fixture(vm_path, VMESHInterface, allocate_rpc_port()) as vm,
    ):
        test_swap(btc, vm)
        test_swap(vm, btc)
    with (
        Fixture(bch_path, BCHInterface, allocate_rpc_port()) as bch,
        Fixture(vm_path, VMESHInterface, allocate_rpc_port()) as vm,
    ):
        test_bch_covenant(bch, vm)
        test_swap(vm, bch)


if __name__ == "__main__":
    main()
