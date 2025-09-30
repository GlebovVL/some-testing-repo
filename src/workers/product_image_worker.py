import asyncio
import base64
import io
import json
import os
from typing import Any, Dict, List, Optional, Tuple

import pika
import redis
from loguru import logger
from PIL import Image
from pydantic import BaseModel

from src.workers.compositors.composer import ImageCompositor
from src.workers.extractors.characteristics import CharacteristicExtractor
from src.workers.generators.background import BackgroundGenerator
from src.workers.generators.text import TextGenerator
from src.workers.removers.background_remover import BackgroundRemover


class FinalResult(BaseModel):
    title: str
    description: str
    image_url: Optional[str] = None
    image_b64: Optional[str] = None


class JobStatusUpdate(BaseModel):
    status: str
    message: Optional[str] = None
    result: Optional[FinalResult] = None


REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))
RABBITMQ_HOST = os.getenv("RABBITMQ_HOST", "localhost")
TASK_QUEUE_NAME = "marketplace_card_tasks"
JOB_STATUS_PREFIX = "job:"
JOB_EXPIRY_SECONDS = 3600  # 1 hour


class ProductImageWorker:
    """
    Worker for processing marketplace card generation tasks.
    """

    def __init__(self) -> None:
        """Initialize the worker with required components."""
        self.extractor = CharacteristicExtractor()
        self.text_generator = TextGenerator()
        self.background_remover = BackgroundRemover()
        self.background_generator = BackgroundGenerator()
        self.compositor = ImageCompositor()

        try:
            self.redis = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, db=0, decode_responses=True)
            self.redis.ping()
            print("Worker connected to Redis")
        except redis.exceptions.ConnectionError as e:
            print(f"Worker failed to connect to Redis: {e}")
            self.redis = None

        try:
            self.connection = pika.BlockingConnection(pika.ConnectionParameters(host=RABBITMQ_HOST))
            self.channel = self.connection.channel()
            self.channel.queue_declare(queue=TASK_QUEUE_NAME, durable=True)
            self.channel.basic_qos(prefetch_count=1)
            print("Worker connected to RabbitMQ")
        except pika.exceptions.AMQPConnectionError as e:
            print(f"Worker failed to connect to RabbitMQ: {e}")
            self.connection = None
            self.channel = None

    def _update_job_status(
        self, job_id: str, status: str, message: Optional[str] = None, result: Optional[FinalResult] = None
    ) -> None:
        """Updates the job status in Redis."""
        if not self.redis:
            print(f"Cannot update status for job {job_id}: No Redis connection.")
            return

        job_key = f"{JOB_STATUS_PREFIX}{job_id}"
        try:
            status_data = JobStatusUpdate(status=status, message=message, result=result)
            ttl = self.redis.ttl(job_key)
            if ttl < 0:
                ttl = JOB_EXPIRY_SECONDS
            self.redis.setex(job_key, ttl, status_data.model_dump_json(exclude_none=True))
            print(f"Job {job_id} status updated to: {status}")
        except redis.exceptions.RedisError as e:
            print(f"Redis error updating status for job {job_id}: {e}")
        except Exception as e:
            print(f"Unexpected error updating status for job {job_id}: {e}")

    async def _generate_seo_text(
        self, job_id: str, specs: Dict[str, Any], audience: Optional[str], marketplaces: Optional[List[str]]
    ) -> Tuple[str, str]:
        """Generates SEO title and description."""
        title, description = await self.text_generator.generate(specs, audience, marketplaces)
        logger.info(f"Job {job_id}: SEO text generated.")
        return title, description

    async def _generate_infographic_image(
        self,
        job_id: str,
        product_image_nobg: Image.Image,
        specs: Dict[str, Any],
        style_preference: Optional[str],
        target_audience: Optional[str],
        width: int,
        height: int,
    ) -> bytes:
        """Generates the infographic image with background and key specs overlay."""
        print(f"Job {job_id}: Generating infographic image...")

        product_type = specs.get("product_type", "unknown")
        print(f"Job {job_id}: Generating background description...")
        background_description = await self.background_generator.generate_background_description(
            product_type, specs, style_preference, target_audience
        )
        logger.info(f"Job {job_id}: Background description generated: {background_description[:100]}...")

        # 2. Generate background image
        logger.info(f"Job {job_id}: Generating background image...")
        background = await self.background_generator.generate_background(width, height, background_description)
        logger.info(f"Job {job_id}: Background image generated.")

        # 3. Compose final image with product and key specs
        logger.info(f"Job {job_id}: Composing final image...")
        final_image = await self.compositor.compose_image(product_image_nobg, background, specs)
        logger.info(f"Job {job_id}: Final image composed.")

        output = io.BytesIO()
        final_image.save(output, format="PNG")
        output_bytes = output.getvalue()

        return output_bytes

    async def process_task(self, task_data: Dict[str, Any]) -> None:
        """
        Processes a marketplace card generation task according to the MVP workflow.
        """
        job_id = task_data.get("job_id", "unknown")
        print(f"Processing job: {job_id}")

        try:
            self._update_job_status(job_id, status="Acquiring Data")

            product_info_source = task_data.get("product_description") or task_data.get("product_id")
            image_b64 = task_data["image_b64"]
            width = task_data.get("output_width", 1024)
            height = task_data.get("output_height", 1024)
            target_audience = task_data.get("target_audience")
            style_preference = task_data.get("style_preference")
            target_marketplaces = task_data.get("target_marketplaces")

            image_bytes = base64.b64decode(image_b64)
            source_image = Image.open(io.BytesIO(image_bytes))
            print(f"Job {job_id}: Source image loaded.")

            if task_data.get("product_id"):
                print(f"Job {job_id}: Fetching details for product ID {task_data['product_id']} (Placeholder)")
                specs = {"product_id": task_data["product_id"], "feature1": "value1_db", "name": "DB Product"}
            elif task_data.get("product_description"):
                print(f"Job {job_id}: Extracting specs from description...")
                specs = await self.extractor.extract(task_data["product_description"])
                print(f"Job {job_id}: Specs extracted: {specs}")
            else:
                raise ValueError("No product identifier (ID or description) found in task data.")

            print(f"Job {job_id}: Removing background...")
            image_bytes_nobg = await self.background_remover.remove(image_bytes)
            product_image_nobg = Image.open(io.BytesIO(image_bytes_nobg))
            if product_image_nobg.mode != "RGBA":
                product_image_nobg = product_image_nobg.convert("RGBA")
            print(f"Job {job_id}: Background removed.")

            self._update_job_status(job_id, status="Generating Content")

            text_task = self._generate_seo_text(job_id, specs, target_audience, target_marketplaces)
            image_task = self._generate_infographic_image(
                job_id, product_image_nobg, specs, style_preference, target_audience, width, height
            )

            (title, description), final_image_bytes = await asyncio.gather(text_task, image_task)

            self._update_job_status(job_id, status="Finalizing")

            final_image_b64 = base64.b64encode(final_image_bytes).decode("utf-8")

            final_result = FinalResult(title=title, description=description, image_b64=final_image_b64)

            self._update_job_status(job_id, status="Completed", result=final_result)
            print(f"Job {job_id} completed successfully.")

        except Exception as e:
            print(f"Error processing job {job_id}: {e}")
            import traceback

            traceback.print_exc()
            self._update_job_status(job_id, status="Error", message=str(e))

    def start(self) -> None:
        """Start the worker to consume tasks from the queue."""
        if not self.channel or not self.redis:
            print("Worker cannot start due to missing Redis or RabbitMQ connection.")
            return

        def callback(ch, method, properties, body):
            print(f"Received message: {method.delivery_tag}")
            try:
                task_data = json.loads(body)
                job_id = task_data.get("job_id", "unknown")
                print(f"Processing task for job: {job_id}")

                asyncio.run(self.process_task(task_data))

            except json.JSONDecodeError:
                print(f"Failed to decode message body: {body}")
                ch.basic_reject(delivery_tag=method.delivery_tag, requeue=False)
            except Exception as e:
                print(f"Critical error processing message {method.delivery_tag}: {e}")
                job_id = task_data.get("job_id", "unknown") if "task_data" in locals() else "unknown"
                if job_id != "unknown":
                    self._update_job_status(job_id, status="Error", message=f"Worker failed critically: {e}")
                ch.basic_ack(delivery_tag=method.delivery_tag)
            else:
                ch.basic_ack(delivery_tag=method.delivery_tag)
                print(f"Acknowledged message: {method.delivery_tag}")

        self.channel.basic_consume(queue=TASK_QUEUE_NAME, on_message_callback=callback)

        print("Worker started. Waiting for tasks...")
        try:
            self.channel.start_consuming()
        except KeyboardInterrupt:
            print("Worker stopping...")
        finally:
            if self.connection and self.connection.is_open:
                self.connection.close()
            print("Worker stopped.")


if __name__ == "__main__":
    from dotenv import load_dotenv

    load_dotenv()

    worker = ProductImageWorker()
    worker.start()
