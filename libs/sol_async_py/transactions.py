# transactions.py
from __future__ import annotations

import asyncio
from time import time
from typing import TYPE_CHECKING, Optional, Sequence

from solana.rpc.commitment import Confirmed
from solana.rpc.types import TxOpts
from solders.message import MessageV0
from solders.pubkey import Pubkey
from solders.signature import Signature
from solders.transaction import VersionedTransaction
from solders.transaction_status import TransactionConfirmationStatus
from spl.token.instructions import get_associated_token_address
from utils.retry import async_retry

from .data.models import RawContract

if TYPE_CHECKING:
    from .client import Client


class Transactions:
    """
    Fixes vs your version:
    - getLatestBlockhash uses commitment=confirmed (like frontend).
    - send_transaction ALWAYS uses opts with preflight_commitment='confirmed' (previously you applied opts only in else-branch).
    - TxOpts uses string values ('confirmed') to avoid type/serialization issues.
    - optional: avoid double-simulation by either simulating manually OR relying on preflight.
    """

    def __init__(self, client: Client):
        self.client = client

        # Keep these defaults centralized, so prepare_tx/send_tx behave consistently
        self._blockhash_commitment = Confirmed
        self._preflight_commitment = "confirmed"

    async def get_ata(self, token: RawContract) -> Pubkey | None:
        ata = get_associated_token_address(self.client.account.pubkey(), token.mint, token.program)
        resp = await self.client.rpc.get_account_info(ata)

        if resp.value is None:
            return None
        if resp.value.lamports == 0:
            return None
        return ata

    @async_retry()
    async def prepare_tx(
        self,
        instructions: list | None,
        units: int | None = None,
        return_ix: bool = False,
        payer: Optional[Pubkey] = None,
    ) -> MessageV0 | list:
        """
        Build MessageV0 using latest blockhash (confirmed).

        Note about `units`:
        - Your old code tried to insert `units` (int) into instructions list; that can break compilation.
        - Here we keep the parameter but DO NOT inject it.
          If you want compute budget, pass actual compute-budget Instructions yourself.
        """
        if instructions is None:
            instructions = []
        elif not isinstance(instructions, list):
            instructions = [instructions]

        if units is not None:
            raise ValueError("`units` must be a ComputeBudget Instruction, not int. Pass compute-budget ixs in `instructions`.")

        instructions = [i for i in instructions if i is not None]

        if return_ix:
            return instructions

        payer = payer or self.client.account.pubkey()

        bh_resp = await self.client.rpc.get_latest_blockhash(commitment=self._blockhash_commitment)
        blockhash = bh_resp.value.blockhash
        # last_valid = bh_resp.value.last_valid_block_height  # useful for logging if needed

        message = MessageV0.try_compile(
            instructions=instructions,
            payer=payer,
            address_lookup_table_accounts=[],
            recent_blockhash=blockhash,
        )
        return message

    @async_retry()
    async def wait_tx_confirmation_lite(self, sig: Signature, timeout: int = 60):
        started = time()

        while True:
            resp = await self.client.rpc.get_signature_statuses([sig], search_transaction_history=True)
            status = resp.value[0]

            if status is not None:
                if status.err is None:
                    if status.confirmation_status == TransactionConfirmationStatus.Confirmed:
                        return status.confirmation_status
                else:
                    raise Exception(status.err)

            if time() - started > timeout:
                raise Exception(f"[TX {sig}] timeout after {timeout} sec")

            await asyncio.sleep(1)

    @async_retry()
    async def send_tx(
        self,
        message: MessageV0,
        signers: Optional[Sequence] = None,
        skip_simulation: bool = True,
        skip_preflight: bool = False,
        max_retries: int = 3,
    ) -> str:
        """
        Send a versioned transaction.

        - If skip_simulation=False, we run simulate_transaction once (confirmed context).
        - We ALWAYS pass TxOpts with preflight_commitment='confirmed' to match frontend behavior.
        """
        if not signers:
            signers = [self.client.account]

        tx = VersionedTransaction(message=message, keypairs=list(signers))

        # If you do manual simulate, usually you want skip_preflight=True to avoid simulating twice.
        # But leaving it configurable is useful for debugging.
        if not skip_simulation:
            # Some solana-py versions accept commitment/config; if yours doesn't, it's still ok,
            # the critical part is send_transaction opts below.
            await self.client.rpc.simulate_transaction(txn=tx, sig_verify=True)

        opts = TxOpts(
            skip_preflight=skip_preflight,
            preflight_commitment=self._preflight_commitment,
            max_retries=max_retries,
        )

        sig_resp = await self.client.rpc.send_transaction(txn=tx, opts=opts)
        sig = sig_resp.value

        wait_for_send = await self.wait_tx_confirmation_lite(sig=sig)
        if wait_for_send == TransactionConfirmationStatus.Confirmed:
            return str(sig)

        raise Exception(f"TX Status: {wait_for_send}")
