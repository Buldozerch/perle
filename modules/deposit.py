import asyncio
import random
import time

from loguru import logger
from web3.types import TxParams

from data.settings import Settings
from libs.eth_async.client import Client
from libs.eth_async.data.models import Network, Networks, TokenAmount
from libs.sol_async_py.client import Client as SolClient
from utils.browser import Browser
from utils.db_api.models import Wallet
from utils.retry import async_retry


class Deposit:
    def __init__(self, wallet: Wallet, solana_client: SolClient) -> None:
        self.wallet = wallet
        self.client = None
        self.browser = Browser(wallet=wallet)
        self.solana_client = solana_client

    async def deposit(self):
        if not await self.choose_deposit_client() or not self.client:
            logger.warning(f"{self.wallet} can't choose deposit client for bridge to solana")
            return False
        logger.info(f"{self.wallet} success choose EVM network for deposit: {self.client.network.name}")
        balance = await self.client.wallet.balance()
        coingecko_price = await self.get_coingecko_price(network_name=self.client.network.name)
        deposit_amount = random.uniform(Settings().deposit_amount_min, Settings().deposit_amount_max)
        amount_to_bridge = deposit_amount / coingecko_price
        if balance.Ether <= amount_to_bridge:
            amount_to_bridge = Settings().deposit_amount_min / coingecko_price
        amount_to_bridge = TokenAmount(amount=amount_to_bridge)
        if not await self.relay_bridge(amount=amount_to_bridge):
            logger.warning(f"{self.wallet} can't bridge {amount_to_bridge.Ether} ETH from EVM client to Solana")
            return False
        return await self.wait_deposit()

    @async_retry()
    async def wait_deposit(
        self,
    ):
        timeout = 600
        start_time = time.time()

        while True:
            elapsed = time.time() - start_time
            if elapsed > timeout:
                logger.warning(f"{self.wallet} deposit to Solana did not arrive after {timeout} seconds")
                return False

            logger.info(f"{self.wallet} waiting for deposit to Solana (elapsed: {int(elapsed)}s)")
            balance = await self.solana_client.wallet.balance()
            if balance.Ether > 0.01:
                logger.info(f"{self.wallet} deposit detected")
                return True

            await asyncio.sleep(5)

    @async_retry()
    async def relay_bridge(self, amount: TokenAmount):
        if not self.client:
            return False
        json_data = {
            "user": f"{self.client.account.address}",
            "originChainId": self.client.network.chain_id,
            "destinationChainId": 792703809,
            "originCurrency": "0x0000000000000000000000000000000000000000",
            "destinationCurrency": "11111111111111111111111111111111",
            "recipient": self.wallet.address,
            "tradeType": "EXACT_INPUT",
            "amount": f"{amount.Wei}",
            "referrer": "relay.link",
            "useDepositAddress": False,
            "topupGas": False,
            "explicitDeposit": True,
        }
        response = await self.browser.post(url="https://api.relay.link/quote", json=json_data)
        data = response.json()
        if "INSUFFICIENT_LIQUIDITY" in str(data):
            logger.warning(f"{self.wallet} relay don't  have enough liquidity for bridge")
            return False
        logger.debug(data)
        step = data["steps"][0]["items"][0]["data"]
        to_address = step["to"]
        tx_data = step["data"]
        to_address = self.client.w3.to_checksum_address(to_address)
        tx_params = TxParams(to=to_address, data=tx_data, value=amount.Wei)

        tx = await self.client.transactions.sign_and_send(tx_params=tx_params)

        receipt = await tx.wait_for_receipt(self.client, timeout=60)

        if receipt and tx.params:
            status = receipt.get("status", 1)
            if status == 0:
                return False
            logger.success(f"{self.wallet} EVM {self.client.network.name} transaction confirmed: {tx.hash.hex() if tx.hash else 0}")

            return True
        else:
            return False

    async def choose_deposit_client(self):
        network_values = [value for key, value in Networks.__dict__.items() if isinstance(value, Network)]
        random.shuffle(network_values)
        eth_price = 2000
        for network in network_values:
            if network.name in Settings().network_for_bridge:
                try:
                    client = Client(private_key=self.wallet.deposit_private_key, proxy=self.wallet.proxy, network=network)
                    if network.coin_symbol == "ETH" and not eth_price:
                        coingecko_price = await self.get_coingecko_price(network_name=client.network.name)
                        eth_price = coingecko_price
                    elif network.coin_symbol == "ETH" and eth_price:
                        coingecko_price = eth_price
                    else:
                        coingecko_price = await self.get_coingecko_price(network_name=client.network.name)
                    logger.debug(network.name)
                    logger.debug(coingecko_price)
                    amount_to_bridge = Settings().deposit_amount_min / coingecko_price
                    logger.debug(amount_to_bridge)
                    balance = await client.wallet.balance()
                    logger.debug(balance)
                    if float(balance.Ether) > amount_to_bridge:
                        self.client = client
                        return True
                except Exception as e:
                    logger.warning(f"{self.wallet} can't check network {network.name} error: {e}")
                    continue
        return False

    @async_retry()
    async def get_coingecko_price(self, network_name: str):
        if network_name == "polygon":
            token = "polygon-ecosystem-token"
        else:
            token = "ethereum"
        coingecko_url = f"https://api.coingecko.com/api/v3/simple/price?ids={token}&vs_currencies=usd"
        coingecko_request = await self.browser.get(url=coingecko_url)
        try:
            coingecko_data = coingecko_request.json()
            return coingecko_data[token]["usd"]
        except Exception as e:
            logger.error(f"{self.wallet} coingecko wrong. Return 1850$ for ETH")
            return 1850
