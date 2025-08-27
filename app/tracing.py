"""OpenTelemetry tracing setup for RTSP Music Tagger."""

import logging
import os
from urllib.parse import urlparse

from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import (
    OTLPSpanExporter as OTLPSpanExporterGRPC,
)
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter

# Note: Instrumentation packages are not available in this version
# from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
# from opentelemetry.instrumentation.aiohttp import AioHttpClientInstrumentor
# from opentelemetry.instrumentation.asyncio import AsyncioInstrumentor
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter

# Note: Sampling configuration simplified for compatibility

logger = logging.getLogger(__name__)


def setup_tracing(
    service_name: str = "rtsp-music-tagger",
    endpoint: str | None = None,
    sample_rate: float = 1.0,
    enable_fastapi: bool = True,
    enable_aiohttp: bool = True,
    enable_asyncio: bool = True,
    enable_console_exporter: bool = False,
    otlp_timeout: int = 30,
    otlp_insecure: bool | None = None,
) -> None:
    """Setup OpenTelemetry tracing.

    Args:
        service_name: Name of the service for traces
        endpoint: OTLP endpoint URL (defaults to env var OTEL_EXPORTER_OTLP_ENDPOINT)
        sample_rate: Sampling rate (0.0 to 1.0)
        enable_fastapi: Whether to instrument FastAPI
        enable_aiohttp: Whether to instrument aiohttp
        enable_asyncio: Whether to instrument asyncio
        enable_console_exporter: Whether to enable console exporter for debugging
    """
    # Get endpoint from environment if not provided
    if endpoint is None:
        endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT")

    # Create resource with service information
    resource = Resource.create(
        {
            "service.name": service_name,
            "service.version": "0.1.0",
            "deployment.environment": os.getenv("ENVIRONMENT", "development"),
        }
    )

    # Create tracer provider (simplified sampling for compatibility)
    provider = TracerProvider(
        resource=resource,
    )

    # Add console exporter if enabled (useful for debugging and testing)
    if enable_console_exporter or os.getenv("OTEL_CONSOLE_EXPORTER", "").lower() in (
        "true",
        "1",
        "yes",
    ):
        console_exporter = ConsoleSpanExporter()
        provider.add_span_processor(BatchSpanProcessor(console_exporter))
        logger.info("Added console span exporter for tracing")

    # Add OTLP exporter if endpoint is provided and not empty
    if endpoint and endpoint.strip():
        endpoint_url = endpoint.strip()

        try:
            # Parse the URL to determine the protocol
            parsed_url = urlparse(endpoint_url)

            # Determine if this is gRPC or HTTP based on port and protocol
            is_grpc = (
                parsed_url.scheme in ("grpc", "grpcs")
                or parsed_url.port == 4317
                or (
                    parsed_url.port is None
                    and parsed_url.scheme in ("http", "https")
                    and "4317" in endpoint_url
                )
            )

            # Determine insecure setting
            if otlp_insecure is not None:
                use_insecure = otlp_insecure
            else:
                use_insecure = parsed_url.scheme in ("grpc", "http")

            if is_grpc:
                # For gRPC, use the endpoint as-is (no path needed)
                # Add timeout and retry configuration to handle connectivity issues
                otlp_exporter: OTLPSpanExporterGRPC | OTLPSpanExporter = (
                    OTLPSpanExporterGRPC(
                        endpoint=endpoint_url,
                        timeout=otlp_timeout,
                        insecure=use_insecure,
                    )
                )
                logger.info(
                    f"Added OTLP gRPC span exporter with endpoint: {endpoint_url} "
                    f"(timeout: {otlp_timeout}s, insecure: {use_insecure})"
                )
            else:
                # For HTTP, normalize the endpoint URL
                normalized_endpoint = endpoint_url

                # If endpoint doesn't include the path, add the default OTLP HTTP path
                if not normalized_endpoint.endswith("/v1/traces"):
                    if normalized_endpoint.endswith("/"):
                        normalized_endpoint += "v1/traces"
                    else:
                        normalized_endpoint += "/v1/traces"

                otlp_exporter = OTLPSpanExporter(endpoint=normalized_endpoint)
                logger.info(
                    f"Added OTLP HTTP span exporter with endpoint: {normalized_endpoint}"
                )

            provider.add_span_processor(BatchSpanProcessor(otlp_exporter))

        except Exception as e:
            logger.warning(
                f"Failed to setup OTLP exporter with endpoint {endpoint_url}: {e}"
            )
            # Don't fail the entire setup if OTLP exporter fails
    else:
        logger.info("No OTLP endpoint provided, skipping OTLP exporter")

    # Set the global tracer provider
    trace.set_tracer_provider(provider)

    # Instrument libraries (disabled for now due to dependency issues)
    # if enable_fastapi:
    #     FastAPIInstrumentor.instrument()
    #
    # if enable_aiohttp:
    #     AioHttpClientInstrumentor.instrument()
    #
    # if enable_asyncio:
    #     AsyncioInstrumentor.instrument()


def get_tracer(name: str) -> trace.Tracer:
    """Get a tracer with the given name."""
    return trace.get_tracer(name)


# Convenience functions for common tracing patterns
def trace_recognition(
    provider: str,
    stream: str,
    window_start: str,
) -> trace.Span:
    """Create a span for a recognition attempt."""
    tracer = get_tracer("recognition")
    span = tracer.start_span(
        "recognition.attempt",
        attributes={
            "provider": provider,
            "stream": stream,
            "window_start": window_start,
        },
    )
    return span


def trace_ffmpeg_operation(
    operation: str,
    stream: str,
    **attributes: str,
) -> trace.Span:
    """Create a span for an FFmpeg operation."""
    tracer = get_tracer("ffmpeg")
    span = tracer.start_span(
        f"ffmpeg.{operation}",
        attributes={
            "stream": stream,
            **attributes,
        },
    )
    return span


def trace_database_operation(
    operation: str,
    table: str,
    **attributes: str,
) -> trace.Span:
    """Create a span for a database operation."""
    tracer = get_tracer("database")
    span = tracer.start_span(
        f"database.{operation}",
        attributes={
            "table": table,
            **attributes,
        },
    )
    return span


def trace_web_request(
    method: str,
    endpoint: str,
    **attributes: str,
) -> trace.Span:
    """Create a span for a web request."""
    tracer = get_tracer("web")
    span = tracer.start_span(
        "web.request",
        attributes={
            "http.method": method,
            "http.route": endpoint,
            **attributes,
        },
    )
    return span


def trace_background_job(
    job_name: str,
    **attributes: str,
) -> trace.Span:
    """Create a span for a background job."""
    tracer = get_tracer("background")
    span = tracer.start_span(
        f"background.{job_name}",
        attributes=attributes,
    )
    return span


def trace_detection(
    stream: str,
    window_size_bytes: int,
    **attributes: str,
) -> trace.Span:
    """Create a span for a detection/recognition pipeline."""
    tracer = get_tracer("detection")
    span = tracer.start_span(
        "detection.pipeline",
        attributes={
            "stream": stream,
            "window_size_bytes": window_size_bytes,
            **attributes,
        },
    )
    return span


def trace_shazamio_operation(
    operation: str,
    stream: str,
    **attributes: str,
) -> trace.Span:
    """Create a span for a Shazamio operation."""
    tracer = get_tracer("shazamio")
    span = tracer.start_span(
        f"shazamio.{operation}",
        attributes={
            "stream": stream,
            **attributes,
        },
    )
    return span


def trace_worker_operation(
    operation: str,
    stream: str,
    **attributes: str,
) -> trace.Span:
    """Create a span for a worker operation."""
    tracer = get_tracer("worker")
    span = tracer.start_span(
        f"worker.{operation}",
        attributes={
            "stream": stream,
            **attributes,
        },
    )
    return span


def trace_audio_processing(
    operation: str,
    stream: str,
    audio_size_bytes: int,
    **attributes: str,
) -> trace.Span:
    """Create a span for audio processing operations."""
    tracer = get_tracer("audio")
    span = tracer.start_span(
        f"audio.{operation}",
        attributes={
            "stream": stream,
            "audio_size_bytes": audio_size_bytes,
            **attributes,
        },
    )
    return span


# Context managers for automatic span management
class RecognitionSpan:
    """Context manager for recognition spans."""

    def __init__(
        self,
        provider: str,
        stream: str,
        window_start: str,
        parent_span: trace.Span | None = None,
    ) -> None:
        self.provider = provider
        self.stream = stream
        self.window_start = window_start
        self.parent_span = parent_span
        self.span: trace.Span | None = None

    def __enter__(self) -> trace.Span:
        # Create span with parent context if provided
        if self.parent_span:
            with trace.use_span(self.parent_span, end_on_exit=False):
                self.span = trace_recognition(
                    self.provider,
                    self.stream,
                    self.window_start,
                )
        else:
            self.span = trace_recognition(
                self.provider,
                self.stream,
                self.window_start,
            )
        return self.span

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: object,
    ) -> None:
        if self.span:
            if exc_type:
                self.span.set_status(trace.Status(trace.StatusCode.ERROR, str(exc_val)))
            self.span.end()


class FFmpegSpan:
    """Context manager for FFmpeg operation spans."""

    def __init__(
        self,
        operation: str,
        stream: str,
        parent_span: trace.Span | None = None,
        **attributes: str,
    ) -> None:
        self.operation = operation
        self.stream = stream
        self.parent_span = parent_span
        self.attributes = attributes
        self.span: trace.Span | None = None

    def __enter__(self) -> trace.Span:
        # Create span with parent context if provided
        if self.parent_span:
            with trace.use_span(self.parent_span, end_on_exit=False):
                self.span = trace_ffmpeg_operation(
                    self.operation,
                    self.stream,
                    **self.attributes,
                )
        else:
            self.span = trace_ffmpeg_operation(
                self.operation,
                self.stream,
                **self.attributes,
            )
        return self.span

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: object,
    ) -> None:
        if self.span:
            if exc_type:
                self.span.set_status(trace.Status(trace.StatusCode.ERROR, str(exc_val)))
            self.span.end()


class DatabaseSpan:
    """Context manager for database operation spans."""

    def __init__(
        self,
        operation: str,
        table: str,
        **attributes: str,
    ) -> None:
        self.operation = operation
        self.table = table
        self.attributes = attributes
        self.span: trace.Span | None = None

    def __enter__(self) -> trace.Span:
        self.span = trace_database_operation(
            self.operation,
            self.table,
            **self.attributes,
        )
        return self.span

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: object,
    ) -> None:
        if self.span:
            if exc_type:
                self.span.set_status(trace.Status(trace.StatusCode.ERROR, str(exc_val)))
            self.span.end()


class DetectionSpan:
    """Context manager for detection pipeline spans."""

    def __init__(
        self,
        operation: str,
        stream: str,
        window_size_bytes: int,
        parent_span: trace.Span | None = None,
        **attributes: str,
    ) -> None:
        self.operation = operation
        self.stream = stream
        self.window_size_bytes = window_size_bytes
        self.parent_span = parent_span
        self.attributes = attributes
        self.span: trace.Span | None = None

    def __enter__(self) -> trace.Span:
        # Create span with parent context if provided
        if self.parent_span:
            with trace.use_span(self.parent_span, end_on_exit=False):
                self.span = trace_detection(
                    self.stream,
                    self.window_size_bytes,
                    operation=self.operation,
                    **self.attributes,
                )
        else:
            self.span = trace_detection(
                self.stream,
                self.window_size_bytes,
                operation=self.operation,
                **self.attributes,
            )
        return self.span

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: object,
    ) -> None:
        if self.span:
            if exc_type:
                self.span.set_status(trace.Status(trace.StatusCode.ERROR, str(exc_val)))
            self.span.end()


class ShazamioSpan:
    """Context manager for Shazamio operation spans."""

    def __init__(
        self,
        operation: str,
        stream: str,
        parent_span: trace.Span | None = None,
        **attributes: str,
    ) -> None:
        self.operation = operation
        self.stream = stream
        self.parent_span = parent_span
        self.attributes = attributes
        self.span: trace.Span | None = None

    def __enter__(self) -> trace.Span:
        # Create span with parent context if provided
        if self.parent_span:
            with trace.use_span(self.parent_span, end_on_exit=False):
                self.span = trace_shazamio_operation(
                    self.operation,
                    self.stream,
                    **self.attributes,
                )
        else:
            self.span = trace_shazamio_operation(
                self.operation,
                self.stream,
                **self.attributes,
            )
        return self.span

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: object,
    ) -> None:
        if self.span:
            if exc_type:
                self.span.set_status(trace.Status(trace.StatusCode.ERROR, str(exc_val)))
            self.span.end()


class WorkerSpan:
    """Context manager for worker operation spans."""

    def __init__(
        self,
        operation: str,
        stream: str,
        parent_span: trace.Span | None = None,
        **attributes: str,
    ) -> None:
        self.operation = operation
        self.stream = stream
        self.parent_span = parent_span
        self.attributes = attributes
        self.span: trace.Span | None = None

    def __enter__(self) -> trace.Span:
        # Create span with parent context if provided
        if self.parent_span:
            with trace.use_span(self.parent_span, end_on_exit=False):
                self.span = trace_worker_operation(
                    self.operation,
                    self.stream,
                    **self.attributes,
                )
        else:
            self.span = trace_worker_operation(
                self.operation,
                self.stream,
                **self.attributes,
            )
        return self.span

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: object,
    ) -> None:
        if self.span:
            if exc_type:
                self.span.set_status(trace.Status(trace.StatusCode.ERROR, str(exc_val)))
            self.span.end()


class AudioProcessingSpan:
    """Context manager for audio processing spans."""

    def __init__(
        self,
        operation: str,
        stream: str,
        audio_size_bytes: int,
        **attributes: str,
    ) -> None:
        self.operation = operation
        self.stream = stream
        self.audio_size_bytes = audio_size_bytes
        self.attributes = attributes
        self.span: trace.Span | None = None

    def __enter__(self) -> trace.Span:
        self.span = trace_audio_processing(
            self.operation,
            self.stream,
            self.audio_size_bytes,
            **self.attributes,
        )
        return self.span

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: object,
    ) -> None:
        if self.span:
            if exc_type:
                self.span.set_status(trace.Status(trace.StatusCode.ERROR, str(exc_val)))
            self.span.end()
