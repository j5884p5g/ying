#!/usr/bin/env python3
"""Test script for OTLP connectivity."""

import os
import sys
import time
from pathlib import Path

# Add the app directory to the path
sys.path.insert(0, str(Path(__file__).parent.parent / "app"))

from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter


def test_otlp_connection(endpoint: str, insecure: bool = False, timeout: int = 30):
    """Test OTLP connection to the specified endpoint."""
    print(f"Testing OTLP connection to: {endpoint}")
    print(f"  Insecure: {insecure}")
    print(f"  Timeout: {timeout}s")
    print()

    # Create resource
    resource = Resource.create({"service.name": "otlp-test"})

    # Create tracer provider
    provider = TracerProvider(resource=resource)

    # Add console exporter for debugging
    console_exporter = ConsoleSpanExporter()
    provider.add_span_processor(BatchSpanProcessor(console_exporter))

    # Add OTLP exporter
    try:
        otlp_exporter = OTLPSpanExporter(
            endpoint=endpoint,
            timeout=timeout,
            insecure=insecure,
        )
        provider.add_span_processor(BatchSpanProcessor(otlp_exporter))
        print("✓ OTLP exporter created successfully")
    except Exception as e:
        print(f"✗ Failed to create OTLP exporter: {e}")
        return False

    # Set the global tracer provider
    trace.set_tracer_provider(provider)

    # Create a test span
    tracer = trace.get_tracer("otlp-test")
    
    try:
        with tracer.start_span("test.connection") as span:
            span.set_attribute("test.attribute", "test_value")
            span.set_attribute("test.timestamp", str(time.time()))
            print("✓ Test span created successfully")
            time.sleep(1)  # Give time for export
        print("✓ Test span completed successfully")
        return True
    except Exception as e:
        print(f"✗ Failed to create/export test span: {e}")
        return False


def main():
    """Main function."""
    # Get endpoint from environment or use default
    endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "192.168.25.40:4317")
    
    # Check if endpoint has protocol
    if not endpoint.startswith(("http://", "https://", "grpc://", "grpcs://")):
        # Assume gRPC if no protocol specified
        endpoint = f"grpc://{endpoint}"
    
    # Get insecure setting
    insecure = os.getenv("OTEL_EXPORTER_OTLP_INSECURE", "").lower() in ("true", "1", "yes")
    
    # Get timeout
    timeout = int(os.getenv("OTEL_EXPORTER_OTLP_TIMEOUT", "30"))
    
    print("OTLP Connection Test")
    print("===================")
    print()
    
    success = test_otlp_connection(endpoint, insecure, timeout)
    
    print()
    if success:
        print("✓ OTLP connection test completed successfully")
        print("  Check your tracing backend for the test span")
    else:
        print("✗ OTLP connection test failed")
        print()
        print("Troubleshooting tips:")
        print("1. Check if the endpoint is reachable: ping 192.168.25.40")
        print("2. Check if port 4317 is open: telnet 192.168.25.40 4317")
        print("3. Try with insecure mode: OTEL_EXPORTER_OTLP_INSECURE=true")
        print("4. Check if your tracing backend supports gRPC OTLP")
        print("5. Verify SSL/TLS configuration if using secure connections")
    
    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
