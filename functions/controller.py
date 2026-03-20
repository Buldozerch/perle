import asyncio
import httpx
from datetime import datetime, timezone
import random
from time import time
from utils.perle_utils import Task
from pathlib import Path
from openai import OpenAI
from modules.ai import AnswerService, get_subtask_id, extract_wrong_answer
from data.settings import Settings
from data.config import ANSWERS_PATH, FILES_DIR

from loguru import logger

from data.settings import Settings
from typing import List, Literal
from libs.sol_async_py.client import Client
from modules.perle import Perle
from modules.deposit import Deposit
from utils.db_api.models import Wallet
from utils.db_api.wallet_api import mark_twitter_status, mark_discord_as_bad, update_points, update_rank
from utils.resource_manager import ResourceManager
from utils.twitter.twitter_client import TwitterClient
from utils.retry import async_retry



class Controller:
    def __init__(self, client: Client, wallet: Wallet):
        self.client = client
        self.wallet = wallet
        self.perle = Perle(client=client,wallet=wallet)
        self.completed_projects = 0


    async def withdraw_all_balance(self):
        logger.info(f"{self.wallet} start withdraw all balance. To: {self.wallet.withdraw_address}")
        if not self.wallet.withdraw_address:
            logger.warning(f"{self.wallet} don't have withdraw address")
            return False
        balance = await self.client.wallet.balance()
        if float(balance.Ether) < 0.001:
            logger.warning(f"{self.wallet} balance too small for withdraw. Balance: {balance.Ether}")
            return False
        withdraw = await self.client.wallet.transfer_native(to_address=self.wallet.withdraw_address)
        if withdraw:
            logger.success(f"{self.wallet} success withdraw: ~{balance.Ether} SOL to {self.wallet.withdraw_address}")
            return True
        logger.error(f"{self.wallet} can't withdraw: ~{balance.Ether} SOL to {self.wallet.withdraw_address}")
        return False

    async def random_action_sleep(self, claim_badge: bool = False):
        random_sleep = random.randint(Settings().random_pause_between_actions_min, Settings().random_pause_between_actions_max)
        if claim_badge:
            logger.info(f"{self.wallet} will be sleep: {random_sleep}s before check new badge")
        else:
            logger.info(f"{self.wallet} will be sleep: {random_sleep}s before complete quest")
        await asyncio.sleep(random_sleep)

    async def main_action(self):
        await self.perle.initializate()
        # stats = await self.perle.get_season_stats()
        await self.complete_all_projects()
        await self.claim_badges()
        await self.update_points_rank()

    async def update_points_rank(self):
        points = await self.perle.get_season_points()
        total_points = points.get("total_points", 0)
        rank = points.get("rank", 0)
        update_points(address=self.wallet.address, points=total_points)
        update_rank(address=self.wallet.address, rank=rank)
        logger.info(f"{self.wallet} have points: {total_points}. Have rank: {rank}")

    async def complete_all_projects(self):
        random_count_complete_projects = random.randint(Settings().random_complete_project_min, Settings().random_complete_project_max)
        logger.info(f"{self.wallet} will be complete {random_count_complete_projects if random_count_complete_projects != 0 else 'ALL'} projects in this cycle")
        all_projects = await self.perle.get_all_projects()
        random.shuffle(all_projects.get("data"))
        for project in all_projects.get("data"):
            incoming_date = datetime.fromisoformat(project.get("start_at"))
            now = datetime.now(timezone.utc)
            if incoming_date > now:
                logger.debug(f"{self.wallet} found quest {project.get('name')}. Quest not started yet. Skip")
                continue
            project_id = project.get("id")
            if project_id == "1ba3252c-7a81-451b-8bb4-687fbe8b1e84" and Settings().skip_pictures_tasks:
                logger.info(f"{self.wallet} found picture quest. Skip Pictures Tasks in settings: {Settings().skip_pictures_tasks}. Skip")
                continue
            detail = await self.perle.get_detail_project_info(project_id=project_id)
            logger.debug(detail)
            if detail.get("is_eligible") and not detail.get("is_hidden"):
                logger.info(f"{self.wallet} start complete project: {project.get('name')}")
                await self.complete_project(project_id=project_id)
            else:
                logger.debug(f"{self.wallet} project: {project.get('name')}. Don't eligible now or hidden")
            await asyncio.sleep(3)
            if random_count_complete_projects != 0 and self.completed_projects >= random_count_complete_projects:
                logger.success(f"{self.wallet} success complete {self.completed_projects} in this cycle")
                return True
        return True

    async def complete_project(self, project_id: str):
        join = await self.perle.join_project(project_id=project_id)
        if join.get("detail") != "Project already joined":
            random_sleep = random.randint(30, 60)
            logger.info(f"{self.wallet} will be sleep {random_sleep}s after join project")
            await asyncio.sleep(random_sleep)
        project_info = await self.perle.get_project_info(project_id=project_id)
        tasks: List[Task] = [Task.model_validate(item) for item in project_info]
        if await self.check_completed_project(tasks=tasks):
            logger.info(f"{self.wallet} already completed project")
            return True
        task_number = 0
        for task in tasks:
            task_number += 1
            logger.debug(task)
            if not task.is_joined:
                await self.perle.join_quest(quest_id=task.id)
            if task.can_not_answer_type == "qa_pending":
                logger.debug(f"{self.wallet} task N{task_number} {task.task.name} pending approve. Skip")
                continue

            if task.can_not_answer_type == "completed":
                logger.debug(f"{self.wallet} task N{task_number} {task.task.name} already completed")
                continue
            await self.complete_task_with_verify(project_id=project_id, task=task, task_number=task_number)

        if await self.check_completed_project(project_id=project_id):
            logger.success(f"{self.wallet} success complete project")
            self.completed_projects += 1
            random_sleep = random.randint(Settings().random_pause_between_projects_min, Settings().random_pause_between_projects_max)
            logger.info(f"{self.wallet} will be sleep {random_sleep}s after success complete project")
            await asyncio.sleep(random_sleep)
            return True
        else:
            logger.warning(f"{self.wallet} project not complete")
            random_sleep = random.randint(Settings().random_pause_between_projects_min, Settings().random_pause_between_projects_max)
            logger.info(f"{self.wallet} will be sleep {random_sleep}s after actions with project")
            await asyncio.sleep(random_sleep)
            return False

    async def complete_task_with_verify(
        self,
        project_id: str,
        task: Task,
        task_number: int,
        max_attempts: int = 5,
    ) -> bool:
        bbox_shrink_factor = 0.75  # множитель для h

        wrong_answers = []
        subtask_id = get_subtask_id(task=task)
        wrong = extract_wrong_answer(task=task, subtask_id=subtask_id)

        if isinstance(wrong, str):
            wrong = wrong.strip()
            if wrong and wrong not in wrong_answers:
                wrong_answers.append(wrong)

        for attempt in range(1, max_attempts + 1):
            # Если bounding_box и уже был провал — патчим ответ напрямую
            patched_bbox = None
            if task.task.type == "bounding_box" and not attempt % 2 and task.answer:
                subtask_id = list(task.answer.keys())[0]
                prev = task.answer[subtask_id]
                if isinstance(prev, dict) and "h" in prev:
                    new_h = max(10, int(prev["h"] * (bbox_shrink_factor - 0.12 * (attempt - 1))))
                    patched_bbox = {**prev, "h": new_h}
                    logger.info(f"{self.wallet} bbox shrink: h {prev['h']} -> {new_h}")

            if task.number_of_answers > 6:
                logger.warning(f'{self.wallet} task N{task_number} have {task.number_of_answers} Wrong answers. Skip hard task')
                return False
            ok = await self.complete_task(task=task, task_number=task_number, override_answer=patched_bbox, wrong_answers=wrong_answers)


            await asyncio.sleep(7)
            if ok is False:
                logger.warning(f"{self.wallet} task N{task_number} attempt {attempt}/{max_attempts} failed early")
                return False

            fresh = await self._refresh_task(project_id=project_id, task_id=task.id)
            if not fresh:
                logger.warning(f"{self.wallet} can't refresh task state for task_id={task.id}")
                continue

            if fresh.can_not_answer_type == "completed" or fresh.is_correct or fresh.can_not_answer_type == "qa_pending":
                logger.success(f"{self.wallet} task N{task_number} verified correct on attempt {attempt}")
                return True

            wrong = extract_wrong_answer(task=fresh, subtask_id=subtask_id)

            if isinstance(wrong, str):
                wrong = wrong.strip()
                if wrong and wrong not in wrong_answers:
                    wrong_answers.append(wrong)
            if not fresh.is_correct:
                logger.warning(
                    f"{self.wallet} task N{task_number} WRONG on attempt {attempt}/{max_attempts}"
                    + (f", will shrink h next" if task.task.type == "bounding_box" and attempt % 2 else "")
                )
                task = fresh
                continue

            task = fresh

        logger.error(f"{self.wallet} task N{task_number} not verified after {max_attempts} attempts")
        return False

    async def complete_task(self, task: Task, task_number: int, override_answer=None, wrong_answers: list[str] | None = None):
        if task.task.answer_type != "single_choice" and task.task.answer_type != "dropdown":
            logger.warning(f"{self.wallet} unexpected task type: N{task_number} {task.task.answer_type}")
            return False

        await self.random_action_sleep()
        if task.can_not_answer_type == "on_chain_pending":
            payload = await self.perle.answer_sign(quest_id=task.id)
            logger.debug(f"{self.wallet} success get answer data: {payload}")
            if not await self.check_bridge_balance(activity='quest'):
                return False
            if "instructions" not in payload:
                logger.success(f"{self.wallet} not instructions for claim quest. Quest completed successfull before!")
                return True
            await self.perle.send_instructions_payload(payload=payload)
            logger.success(
                f"{self.wallet} success send transaction for quest: N{task_number} {task.task.name}. {task.task.points} points"
            )
            await asyncio.sleep(10)
        if task.project_id == "11bfc811-29df-495a-8670-e5dc94c6d017":
            return await self.complete_social_task(task=task)

        answer_task_id = task.task.answers.get("subtask", [])[0].get("id", "")
        if Settings().openai_proxy:
            http_client = httpx.Client(proxy=Settings().openai_proxy, timeout=60.0)
        else:
            http_client = None
        client = OpenAI(api_key=Settings().openai_api_key, base_url="https://openrouter.ai/api/v1", http_client = http_client)
        service = AnswerService(answers_path=Path(ANSWERS_PATH), client=client, model=Settings().openai_model, picture_model=Settings().openai_picture_model, tts_model=Settings().openai_tts_model, tts_output_dir=Path(FILES_DIR), voice=self.wallet.random_voice)
        if override_answer is not None:
            right_answer = override_answer
        elif task.task.answer_type == "single_choice" and random.random() < (Settings().wrong_chance_answer / 100.0):
            logger.info(f"{self.wallet} chance for wrong answer trigger. Answer will be select randomly for quest")
            right_answer = random.choice(task.task.answers.get("subtask", [])[0].get("answers",[]))
        else:
            right_answer = await service.get_right_answer(task, wrong_answers=wrong_answers)
        audio_task = False
        if isinstance(right_answer, (bytes, bytearray)):
            audio_task = True
        if not right_answer:
            logger.warning(f"{self.wallet} can't get right answer for task: N{task_number} {task.task.name}")
            return False

        answer_for_log = right_answer if not audio_task else "Audio"
        logger.info(
            f"{self.wallet} start complete quest: N{task_number} {task.task.name}. With answer: {answer_for_log}. Points: {task.task.points} "
        )
        if not task.answer or not task.is_correct:
            if audio_task and isinstance(right_answer, (bytes, bytearray)):
                audio_bytes = bytes(right_answer)
                audio_url = await self.perle.get_upload_audio_url(quest_id=task.id, filename=f"audio-recording-{int(time() * 1000 - 2)}.m4a")
                logger.debug(f"Upload links: {audio_url}")
                await self.perle.put_bytes_to_signed_url(upload_url=audio_url["upload_url"], data=audio_bytes)
                right_answer = {}
                await asyncio.sleep(3)
                payload = await self.perle.answer_quest(quest_id=task.id, answer={}, media_url=audio_url["destination_path"])
            else:
                payload = await self.perle.answer_quest(quest_id=task.id, answer={answer_task_id: right_answer})
            logger.debug(f"{self.wallet} success send answer data: {payload}")
            instruction = payload.get("user_task", {})
            if not instruction.get("instructions"):
                return True
            if not await self.check_bridge_balance(activity='quest'):
                return False
            await self.perle.send_instructions_payload(payload=instruction)
            logger.success(
                f"{self.wallet} success send transaction for quest: {task_number} {task.task.name}. {task.task.points} points"
            )
            return True

    @async_retry(retries=10, delay=10)
    async def check_bridge_balance(self, activity: Literal['quest', 'badge']):
        balance = await self.client.wallet.balance()
        need_for_claim = 0.01 if activity == 'badge' else 0.002
        if balance.Ether < need_for_claim:
            logger.warning(f"{self.wallet} sol balance too small for claim {activity}. Balance: {balance.Ether}")
            if not Settings().relay_bridge:
                logger.warning(f"{self.wallet} relay bridge is off. Can't bridge")
                return False
            if not self.wallet.deposit_private_key:
                logger.warning(f"{self.wallet} have small SOL balance and don't have deposit private key for EVM bridge")
                return False
            logger.info(f"{self.wallet} start bridge to Solana")
            deposit = Deposit(wallet=self.wallet, solana_client=self.client)
            if not await deposit.deposit(): 
                return False
            return True
        return True


    async def complete_social_task(self, task: Task):
        if task.task.type == "follow_x":
            if not self.wallet.twitter_token or self.wallet.twitter_status != "OK":
                logger.warning(f"{self.wallet} doesn't have twitter token or twitter status not OK")
                return False
            twitter_client = TwitterClient(user=self.wallet)
            if not await twitter_client.initialize():
                logger.warning(f"{self.wallet} can't initialize Twitter")
                resource_manager = ResourceManager()
                replace = await resource_manager.replace_twitter(id=self.wallet.id)
                if replace:
                    return await self.complete_social_task(task=task)
                else:
                    logger.error(f"{self.wallet} can't initialize and connect Twitter!")
                    return False
            connect = await self.perle.connect_twitter(twitter_client=twitter_client)
            if connect and twitter_client.twitter_account.username == connect:
                if await self.perle.follow_account(twitter_client=twitter_client):
                    await self.random_action_sleep()
                else:
                    mark_twitter_status(id=self.wallet.id, status="BAD")
                    return False
            else:
                logger.warning(f"{self.wallet} twitter already connected and account doesn't match. Can't follow and complete quest")
                return False

        elif task.task.type == "join_discord":
            if not self.wallet.discord_token or self.wallet.discord_status != "OK":
                logger.warning(f"{self.wallet} doesn't have discord token or discord status not OK")
                return False
            connect = await self.perle.connect_discord()
            if not connect:
                resource_manager = ResourceManager()
                replace = await resource_manager.replace_discord(id=self.wallet.id)
                if replace:
                    return await self.complete_social_task(task=task)
                else:
                    logger.error(f"{self.wallet} can't connect Discord and replace token!")
                    return False
            invite = await self.perle.invite_discord()
            if not invite:
                mark_discord_as_bad(id=self.wallet.id)
                return False
        verify = await self.perle.verify_social(quest_id=task.id, user_id=task.user_id)
        if verify.get("success"):
            logger.success(f"{self.wallet} success completed quest: {task.task.name}. +{task.task.points} points")
            return True
        else:
            logger.error(f"{self.wallet} can't completed quest: {task.task.name}")
            return False

    async def claim_badges(self):
        logger.info(f"{self.wallet} start check eligible badges")
        badges = await self.perle.get_badges()
        for badge in badges.get('data'):
            badge_tier = badge.get("tier")
            user_badge = badge.get("user_badge")
            collection_address = badge.get("collection_address")
            if not user_badge:
                continue
            if user_badge.get("is_awarded") and not user_badge.get("is_claimed"):
                logger.info(f"{self.wallet} found unclaimed badge: {badge_tier}")
                if not Settings().claim_badges:
                    logger.info(f"{self.wallet} have unclaimed badge: {badge_tier}. But setting claim badges is OFF. Skip claim")
                    return False
                if not await self.check_bridge_balance(activity='badge'):
                    return False
                if not await self.perle.check_eligible_badges(collection_address=collection_address):
                    logger.warning(f"{self.wallet} some reason badge don't eligible")
                    continue
                if await self.perle.claim_badge(collection_address=collection_address):
                    logger.success(f"{self.wallet} success claim badge: {badge_tier}")
                    await self.random_action_sleep(claim_badge=True)
                    continue 

                logger.warning(f"{self.wallet} can't claim badge: {badge_tier}")
                await self.random_action_sleep(claim_badge=True)
        return True

    def _find_task(self,tasks: list[Task], task_id: str) -> Task | None:
        for t in tasks:
            if str(t.id) == str(task_id):
                return t
        return None

    async def _refresh_task(self, project_id: str, task_id: str) -> Task | None:
        project_info = await self.perle.get_project_info(project_id=project_id)
        tasks = [Task.model_validate(item) for item in project_info]  # это ок для pydantic v2 [web:526]
        return self._find_task(tasks, task_id)

    async def check_completed_project(self, tasks: List[Task] | None = None, project_id: str | None = None):
        if not tasks:
            if not project_id:
                logger.error(f"{self.wallet} can't check completed task without list tasks and project id")
                return False
            project_info = await self.perle.get_project_info(project_id=project_id)
            tasks = [Task.model_validate(item) for item in project_info]
        for task in tasks:
            if task.can_not_answer_type == "completed" or task.is_correct or task.can_not_answer_type == "qa_pending":
                continue
            else:
                return False
        return True

    async def check_airdrop(self):
        return await self.perle.airdrop_login()

    async def save_wallets_csv_info(self):
        await self.perle.initializate()
        await self.update_points_rank()
        await self.perle.save_to_csv()
