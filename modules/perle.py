import base64
import csv
import hashlib
import hmac
import os
import random
from time import time
from typing import Set, Union

from curl_cffi import CurlMime
from faker import Faker
from loguru import logger
from solana.rpc.types import TxOpts
from solders.instruction import AccountMeta, Instruction
from solders.pubkey import Pubkey
from solders.transaction import VersionedTransaction

from libs.base_sol import Base
from libs.sol_async_py.client import Client
from utils.browser import Browser
from utils.captcha.captcha_handler import CloudflareHandler
from utils.db_api.models import Wallet
from utils.db_api.wallet_api import get_random_invite_code, get_wallet_by_address, mark_eligible, update_ref_code, update_session_token
from utils.discord.discord import DiscordInviter, DiscordOAuth
from utils.resource_manager import ResourceManager
from utils.retry import async_retry
from utils.twitter.twitter_client import TwitterClient, TwitterOauthData


class Perle(Base):
    def __init__(self, client: Client, wallet: Wallet):
        super().__init__(client=client, wallet=wallet)
        self.client = client
        self.wallet = wallet
        self.browser = Browser(wallet=wallet)

        self.api = "https://api-service.perle.xyz/api/v1/"
        self.account_info = {}

    @async_retry()
    async def initializate(self):
        if self.wallet.session_token:
            await self.browser._ensure_session()
            self.browser.async_session.cookies.set("session", self.wallet.session_token, domain="perle.xyz", path="/")
        else:
            await self._login()
        me_status_code = await self.me()
        if me_status_code != 200:
            await self._login()
            return await self.initializate()
        make_changes = False
        data = self.account_info
        logger.debug(f"{self.wallet} me data: {data}")
        if not self.wallet.invite_code:
            update_ref_code(address=self.wallet.address, ref_code=data.get("referral_code", ""))
        has_referral = data.get("has_referral")
        if has_referral == "none":
            await self._link_ref()
            make_changes = True
        newsletter_opt = data.get("newsletter_opt_in_season_1")
        if not newsletter_opt and newsletter_opt != False:
            await self._newsletter_opt()
            make_changes = True
        if not data.get("profile_image_url") and 50 > random.randint(1, 100):
            await self._upload_avatar()
            make_changes = True
        if make_changes:
            await self.me()
        return True

    @async_retry()
    async def me(self):
        res = await self.browser.get(url=f"{self.api}users/me")
        data = res.json()
        self.account_info = data
        return res.status_code

    @async_retry()
    async def connect_discord(self):
        await self.me()
        for social in self.account_info.get("socials", []):
            if social.get("type", "") == "discord":
                logger.info(f"{self.wallet} discord already connect")
                return social.get("name", "")
        headers = {
            "accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
            "referer": "https://app.perle.xyz/",
        }
        res = await self.browser.get(url=f"{self.api}tasks/link/discord", headers=headers, allow_redirects=False)
        url = res.headers.get("location")
        discord_oauth = DiscordOAuth(wallet=self.wallet)
        try:
            ds_url, state = await discord_oauth.start_oauth2(oauth_url=url)
        except Exception:
            logger.warning(f"{self.wallet} can't connect discord")
            return False
        headers = {
            "accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
            "referer": "https://discord.com/",
        }
        res = await self.browser.get(url=ds_url)
        logger.success(f"{self.wallet} success connect discord to Perle")
        await self.me()
        for social in self.account_info.get("socials", []):
            if social.get("type", "") == "discord":
                return social.get("name", "")
        return False

    @async_retry()
    async def invite_discord(self):
        discord_inviter = DiscordInviter(wallet=self.wallet, invite_code="joinperle")
        status, text = await discord_inviter.accept_invite()
        if status:
            logger.success(f"{self.wallet} succes join discord Perle")
            return True
        else:
            logger.warning(f"{self.wallet} can't join discord Perle")
            return False

    @async_retry()
    async def connect_twitter(self, twitter_client: TwitterClient):
        await self.me()
        for social in self.account_info.get("socials", []):
            if social.get("type", "") == "x":
                logger.info(f"{self.wallet} twitter already connect")
                return social.get("username", "")
        headers = {
            "accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
            "referer": "https://app.perle.xyz/",
        }

        res = await self.browser.get(
            url=f"{self.api}users/link/twitter",
            headers=headers,
            allow_redirects=False,
        )
        connect = await twitter_client.connect_twitter_to_site_oauth(twitter_auth_url=res.headers.get("location"))
        if connect:
            headers = {
                "accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
                "referer": "https://x.com/",
            }
            res = await self.browser.get(url=connect.callback_url)
            logger.success(f"{self.wallet} success connect twitter to Perle")
            return twitter_client.twitter_account.username

        logger.warning(f"{self.wallet} can't connect twitter to Perle")
        return False

    @async_retry()
    async def follow_account(self, twitter_client: TwitterClient):
        if await twitter_client.follow_account(account_name="PerleLabs"):
            logger.success(f"{self.wallet} success follow to PerleLabs")
            return True
        else:
            logger.warning(f"{self.wallet} can't follow to PerleLabs")
            return True

    @async_retry()
    async def get_badges(self):
        params = {
            "page": "1",
            "take": "25",
            "order": "ASC",
        }
        res = await self.browser.get(url=f"{self.api}users/badges", params=params)
        return res.json()

    @async_retry()
    async def check_eligible_badges(self, collection_address: str):
        json_data = {
            "collection_address": collection_address,
        }
        res = await self.browser.post(url=f"{self.api}nft/check-eligibility", json=json_data)
        return res.json().get("eligible")

    @async_retry()
    async def claim_badge(self, collection_address: str):
        json_data = {
            "collection_address": collection_address,
        }
        res = await self.browser.post(url=f"{self.api}nft/authorize", json=json_data)
        transaction = res.json().get("transaction")
        logger.debug(transaction)
        return await self.send_badge_transaction_b64(tx_b64=transaction)

    @async_retry()
    async def get_upload_audio_url(self, quest_id: str, filename: str) -> dict:
        res = await self.browser.get(
            url=f"{self.api}upload/upload_audio/{quest_id}/url",
            params={"filename": filename, "content_type": "audio/mp4"},
        )
        data = res.json()
        return data

    @async_retry()
    async def put_bytes_to_signed_url(
        self,
        upload_url: str,
        data: Union[bytes, bytearray],
        content_type: str = "audio/mp4",
    ) -> None:
        if not data:
            raise ValueError("Empty upload body")

        resp = await self.browser.put(
            url=upload_url,
            data=bytes(data),
            headers={"Content-Type": content_type},
        )

        if resp.status_code not in (200, 201):
            t = resp.text()
            raise RuntimeError(f"GCS upload failed: {resp.status_code} {t[:200]}")

    @async_retry()
    async def verify_social(self, quest_id: str, user_id: str):
        UAN = "42909d39441d9da04184bd10675acc1659c496da1f3c044458f3c136f1d023e9".strip()

        def make_signature(user_id: str, timestamp: str | int) -> str:
            t = str(timestamp)
            n = f"{user_id}:{t}"
            key = UAN.encode("utf-8")
            msg = n.encode("utf-8")
            return hmac.new(key, msg, hashlib.sha256).hexdigest()

        timestamp = int(time())
        signature = make_signature(user_id=user_id, timestamp=timestamp)
        headers = {"idempotency-key": self._generate_idempotency_key(id=quest_id, op="verify_social")}
        json_data = {"id": quest_id, "timestamp": str(timestamp), "signature": signature}
        logger.debug(json_data)
        res = await self.browser.put(url=f"{self.api}tasks/verify_social", json=json_data, headers=headers)
        return res.json()

    @async_retry()
    async def answer_quest(self, quest_id: str, answer: dict, media_url: str | None = None):
        headers = {"idempotency-key": self._generate_idempotency_key(id=quest_id, op="answer")}
        json_data = {"id": quest_id, "answer": answer}
        if media_url:
            json_data["media_url"] = media_url
        res = await self.browser.put(url=f"{self.api}tasks/answer", json=json_data, headers=headers)
        return res.json()

    @async_retry()
    async def answer_sign(self, quest_id: str):
        res = await self.browser.get(url=f"{self.api}tasks/{quest_id}/answer_sign")
        return res.json()

    @async_retry()
    async def join_quest(self, quest_id: str):
        headers = {"idempotency-key": self._generate_idempotency_key(id=quest_id, op="join")}
        json_data = {
            "id": quest_id,
        }
        res = await self.browser.put(url=f"{self.api}tasks/join", json=json_data, headers=headers)
        return res.json().get("success")

    @async_retry()
    async def get_project_info(self, project_id: str):
        headers = {"idempotency-key": self._generate_idempotency_key(id=project_id, op="tasks")}
        res = await self.browser.get(url=f"{self.api}projects/{project_id}/tasks", headers=headers)
        return res.json()

    @async_retry()
    async def get_detail_project_info(self, project_id: str):
        res = await self.browser.get(url=f"{self.api}projects/{project_id}/detail")
        return res.json()

    @async_retry()
    async def join_project(self, project_id: str):
        headers = {"idempotency-key": self._generate_idempotency_key(id=project_id, op="join_project")}
        json_data = {
            "id": project_id,
        }
        res = await self.browser.put(url=f"{self.api}projects/join", json=json_data, headers=headers)
        return res.json()

    @async_retry()
    async def get_all_projects(self, page: int = 1, already_data: dict | None = None) -> dict:
        params = {
            "order": "DESC",
            "page": page,
            "take": "10",
            "skip": "0",
            "is_completed": "true",
        }
        res = await self.browser.get(url=f"{self.api}projects", params=params)
        data = res.json()
        meta = data.get("meta")
        if already_data:
            already_data["data"].extend(data["data"])
            data = already_data
        if meta.get("has_next_page"):
            return await self.get_all_projects(page=page + 1, already_data=data)
        return data

    @async_retry()
    async def get_season_stats(self, season_slug: str = "season-1"):
        params = {"season_slug": season_slug}
        res = await self.browser.get(url=f"{self.api}users/stats", params=params)
        return res.json()

    @async_retry()
    async def get_season_points(self, season_slug: str = "season-1"):
        params = {"season_slug": season_slug}
        res = await self.browser.get(url=f"{self.api}users/season/points", params=params)
        return res.json()

    async def _login(self):
        captcha = await CloudflareHandler(wallet=self.wallet).handle_turnstile_captcha(
            websiteURL="https://app.perle.xyz", websiteKey="0x4AAAAAAB6bfAENZLl1stHv"
        )
        if not captcha:
            return False
        data = await self._get_message()
        message = data.get("message")
        chain = data.get("chain")
        sig = self.client.account.sign_message(message=message.encode("utf-8"))
        json_data = {
            "wallet_address": self.wallet.address,
            "signature": str(sig),
            "message": message,
            "chain": chain,
            "has_referral": "none",
            "turnstile_token": captcha,
        }
        logger.debug(f"{self.wallet} json data for login: {json_data}")
        res = await self.browser.post(url=f"{self.api}auth/login/wallet", json=json_data, headers={"Alt-Used": "api-service.perle.xyz"})
        session_token = res.cookies.get("session")
        update_session_token(id=self.wallet.id, session_token=session_token)
        self.browser.async_session.cookies.set("session", session_token, domain="perle.xyz", path="/")
        data = res.json()
        if data.get("wallet_address"):
            if data.get("has_referral") != "none":
                logger.success(f"{self.wallet} success login to Perle")
                return True
            else:
                logger.success(f"{self.wallet} success register to Perle")
                return True
        else:
            raise Exception(f"{self.wallet} can't login to Perle")

    async def _newsletter_opt(self):
        json_data = {
            "season_slug": "season-1",
            "opt_in": False,
        }
        res = await self.browser.post(url=f"{self.api}users/newsletter/subscribe", json=json_data)
        data = res.json()
        if data.get("success"):
            logger.debug(f"{self.wallet} success not subscribe")
            return True
        else:
            logger.debug(f"{self.wallet} can't not subscribe")
            return False

    async def _link_ref(self):
        ref_code = get_random_invite_code(id=self.wallet.id)
        json_data = {
            "has_referral": "yes",
            "referral_code": ref_code,
        }
        res = await self.browser.post(url=f"{self.api}auth/link_referral", json=json_data)
        data = res.json()
        if data.get("success"):
            logger.success(f"{self.wallet} success link ref code: {ref_code} to account")
            return True
        else:
            raise Exception(f"{self.wallet} can't link ref code: {ref_code} to account")

    async def _get_message(self):
        params = {
            "chain": "solana",
        }
        res = await self.browser.get(url=f"{self.api}auth/nonce", params=params)
        data = res.json()
        logger.debug(f"{self.wallet} message data: {data}")
        return data

    def _generate_idempotency_key(self, id: str, op: str):
        user_id = self.account_info.get("id")
        op = op
        project_id = id

        s = f"{user_id}{op}{project_id}"
        return hashlib.sha1(s.encode("utf-8")).hexdigest()

    @async_retry()
    async def send_badge_transaction_b64(self, tx_b64: str) -> str:
        raw = base64.b64decode(tx_b64)

        # 1) parse base64 -> VersionedTransaction
        unsigned_or_partial = VersionedTransaction.from_bytes(raw)

        # 2) "sign": пересоздаём, передав keypairs (как в твоём send_tx)
        tx = VersionedTransaction(
            message=unsigned_or_partial.message,
            keypairs=[self.client.account],
        )

        # 3) send exactly like your send_tx does
        opts = TxOpts(
            skip_preflight=False,
            preflight_commitment=self.client.tx._preflight_commitment,  # "confirmed"
            max_retries=3,
        )
        sig_resp = await self.client.rpc.send_transaction(txn=tx, opts=opts)
        sig = sig_resp.value

        await self.client.tx.wait_tx_confirmation_lite(sig=sig)
        return str(sig)

    @async_retry()
    async def send_instructions_payload(self, payload: dict) -> str:
        # 1) Build solders instructions (byte-for-byte data from payload)
        ixs = [self._json_ix_to_solders(ix) for ix in payload.get("instructions", [])]
        if not ixs:
            raise ValueError("Payload has no instructions")

        # 2) Payer must match our signer (like Phantom: wallet == fee payer)
        payer = Pubkey.from_string(payload["payer"])  # Pubkey.from_string expects base58 [web:32]
        me = self.client.account.pubkey()
        if payer != me:
            raise ValueError(f"Payload payer {payer} != client {me}")

        # 3) Ensure we can satisfy all required signatures with our single keypair
        required = self._required_signers_from_payload(payload)
        if required != {me}:
            raise ValueError(f"Unsupported: payload requires extra signers: {sorted(map(str, required))}")

        # 4) Build message using the SAME payer from payload (don’t assume client.account)
        message = await self.client.tx.prepare_tx(ixs, payer=payer)

        # 5) Send with consistent confirmed preflight (implemented inside your rewritten tx.send_tx)
        # Choose ONE:
        # - skip_simulation=True + skip_preflight=False (RPC does preflight simulation once)
        # - skip_simulation=False + skip_preflight=True (you simulate once yourself)
        sig = await self.client.tx.send_tx(
            message=message,
            signers=[self.client.account],
            skip_simulation=True,
            skip_preflight=False,
        )
        return str(sig)

    def _required_signers_from_payload(self, payload: dict) -> Set[Pubkey]:
        signers: Set[Pubkey] = set()

        # Signers declared in instruction metas
        for ix in payload.get("instructions", []):
            for k in ix.get("keys", []) or []:
                if k.get("isSigner"):
                    signers.add(Pubkey.from_string(k["pubkey"]))  # [web:32]

        # Fee payer is always a required signature at message level
        signers.add(Pubkey.from_string(payload["payer"]))  # [web:32]
        return signers

    def _json_ix_to_solders(self, ix: dict) -> Instruction:
        program_id = Pubkey.from_string(ix["programId"])  # [web:32]

        accounts = [
            AccountMeta(
                pubkey=Pubkey.from_string(k["pubkey"]),
                is_signer=bool(k.get("isSigner", False)),
                is_writable=bool(k.get("isWritable", False)),
            )
            for k in (ix.get("keys") or [])
        ]

        data_b64 = ix.get("data", "") or ""
        data = base64.b64decode(data_b64)  # keep exact bytes
        return Instruction(program_id=program_id, accounts=accounts, data=data)  # [web:26]

    async def _upload_avatar(self):
        faker = Faker()
        image_bytes = await self.get_random_photo()

        mp = CurlMime()
        mp.addpart(
            name="file",
            content_type="image/jpeg",
            filename=f"{faker.file_name(category='image', extension='')}.jpg",
            data=image_bytes,
        )

        resp = await self.browser.post(url=f"{self.api}users/me/avatar", multipart=mp)
        data = resp.json()
        if data.get("success"):
            logger.success(f"{self.wallet} success upload avatar to profile")
            return True
        logger.warning(f"{self.wallet} can't upload avatar to profile")
        return False

    @async_retry()
    async def get_random_photo(self):
        random_px = random.randint(256, 300)
        url = f"https://picsum.photos/{random_px}"
        headers = {
            "accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7"
        }
        resp = await self.browser.get(url=url, headers=headers, allow_redirects=False)
        url = resp.headers.get("location")
        picture_resp = await self.browser.get(url=url, headers=headers)
        return picture_resp.content

    async def _replace_proxy(self):
        rm = ResourceManager()
        await rm.mark_proxy_as_bad(self.wallet.id)
        success = await rm.replace_proxy(self.wallet.id)
        if not success:
            logger.error(f"{self.wallet} failed to replace proxy")
            return False
        self.wallet = get_wallet_by_address(address=self.wallet.address)
        self.browser = Browser(wallet=self.wallet)
        return True

    # AIRDROP CHECKER
    async def airdrop_login(self):
        try:
            ip_token = await self.get_ip_token()
        except Exception:
            if not await self._replace_proxy():
                return False
            return await self.airdrop_login()
        logger.debug(ip_token)
        if await self.check_blocking(ip_token=ip_token):
            logger.warning(f"{self.wallet} have block proxy. Try change")
            if not await self._replace_proxy():
                return False
            return await self.airdrop_login()
        message = await self.get_message()
        logger.debug(message)
        sig = self.client.account.sign_message(message=message.encode("utf-8"))
        jwt = await self.get_jwt(signature=str(sig))
        logger.debug(jwt)
        info = await self.get_airdrop_account_info(jwt=jwt)
        logger.debug(info)
        eligible = await self.check_eligible(jwt=jwt)
        logger.debug(eligible)
        mark_eligible(id=self.wallet.id, eligible=eligible.get("eligible"))
        if eligible.get("eligible"):
            logger.success(f"{self.wallet} eligible for airdrop! For {eligible.get('total')} Perle\nPlease contact to dev")
            return True
        logger.warning(f"{self.wallet} don't eligible for airdrop :(")
        return False

    async def check_eligible(self, jwt: str):
        headers = {
            "clq-app-id": "perle",
            "clq-jwt": jwt,
            "referer": "https://register.perle.xyz/flow",
        }
        json_data = {
            "solanaAddresses": [self.wallet.address],
        }
        resp = await self.browser.post(url="https://register.perle.xyz/api/eligibility", headers=headers, json=json_data)
        return resp.json()

    async def get_airdrop_account_info(self, jwt: str):
        headers = {
            "clq-app-id": "perle",
            "clq-jwt": jwt,
            "referer": "https://register.perle.xyz/flow",
        }
        resp = await self.browser.get(url="https://register.perle.xyz/api/account", headers=headers)
        return resp.json()

    async def get_jwt(self, signature: str):
        json_data = {"address": self.wallet.address, "signature": signature}
        resp = await self.browser.post(url="https://register.perle.xyz/api/account/login", json=json_data)
        data = resp.json()
        return data.get("jwtToken")

    async def get_ip_token(self):
        url = "https://ip-info-api.clique.tech/ip/token"
        params = {
            "appId": "perle",
        }
        resp = await self.browser.get(url=url, params=params)
        data = resp.json()
        self.browser.async_session.cookies.set("ip_token", data.get("ipInfoToken"), domain="register.perle.xyz", path="/")
        return data.get("ipInfoToken")

    async def check_blocking(self, ip_token: str):
        url = "https://register.perle.xyz/api/blocking"
        json_data = {"token": ip_token}
        resp = await self.browser.post(url=url, json=json_data)
        data = resp.json()
        return data.get("blocked")

    async def get_message(self):
        params = {
            "address": self.wallet.address,
        }
        url = "https://register.perle.xyz/api/message/tos"
        resp = await self.browser.get(url=url, params=params)
        data = resp.json()
        return data.get("message")

    async def save_to_csv(self, filename="files/accounts.csv"):
        data = self.account_info

        wallet = data.get("wallet_address", None)
        leaderboard = self.wallet.rank

        socials = data.get("socials", [])
        socials_map = {s["type"]: s for s in socials}

        x_name = socials_map.get("x", {}).get("username", None)
        discord_name = socials_map.get("discord", {}).get("username", None)

        new_row = {
            "id": self.wallet.id,
            "wallet": wallet,
            "leaderboard": leaderboard,
            "x_name": x_name,
            "discord_name": discord_name,
        }

        fieldnames = ["id", "wallet", "leaderboard", "x_name", "discord_name"]
        rows = {}

        # Читаем существующие данные
        if os.path.isfile(filename):
            with open(filename, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    rows[int(row["id"])] = row

        # Перезаписываем/добавляем строку по id
        rows[self.wallet.id] = new_row

        # Записываем всё обратно, отсортировано по id
        with open(filename, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            for key in sorted(rows.keys()):
                writer.writerow(rows[key])
