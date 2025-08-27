# Tracing Troubleshooting Guide

## Overview

This guide helps troubleshoot OpenTelemetry tracing connectivity issues in the RTSP Music Tagger application.

The application uses **hierarchical tracing** where spans are properly nested as parent-child relationships, providing better trace visualization and debugging capabilities.

## Common Issues

### 1. OTLP Exporter Connection Failures

**Symptoms:**
```
WARNING opentelemetry.exporter.otlp.proto.grpc.exporter: Transient error StatusCode.UNAVAILABLE encountered while exporting traces to 192.168.25.40:4317, retrying in 0.84s.
```

**Causes:**
- Network connectivity issues
- Incorrect endpoint configuration
- SSL/TLS protocol mismatches
- Tracing backend not running

**Solutions:**

#### A. Test Network Connectivity
```bash
# Test basic connectivity
ping 192.168.25.40

# Test port accessibility
telnet 192.168.25.40 4317
# or
nc -zv 192.168.25.40 4317
```

#### B. Use the OTLP Test Script
```bash
# Test with insecure mode (recommended for initial testing)
OTEL_EXPORTER_OTLP_INSECURE=true python scripts/test_otlp.py

# Test with secure mode
OTEL_EXPORTER_OTLP_INSECURE=false python scripts/test_otlp.py

# Test with custom endpoint
OTEL_EXPORTER_OTLP_ENDPOINT=grpc://your-endpoint:4317 python scripts/test_otlp.py
```

#### C. Configure Environment Variables
```bash
# For insecure connections (no TLS)
export OTEL_EXPORTER_OTLP_INSECURE=true
export OTEL_EXPORTER_OTLP_ENDPOINT=grpc://192.168.25.40:4317

# For secure connections (with TLS)
export OTEL_EXPORTER_OTLP_INSECURE=false
export OTEL_EXPORTER_OTLP_ENDPOINT=grpcs://192.168.25.40:4317

# Custom timeout (default: 30 seconds)
export OTEL_EXPORTER_OTLP_TIMEOUT=60
```

### 2. SSL/TLS Protocol Errors

**Symptoms:**
```
SSL_ERROR_SSL: error:100000f7:SSL routines:OPENSSL_internal:WRONG_VERSION_NUMBER
```

**Causes:**
- Protocol mismatch between client and server
- Incorrect endpoint scheme (grpc vs grpcs)
- Server expecting insecure connection but client using secure

**Solutions:**

#### A. Check Endpoint Scheme
```bash
# For insecure gRPC (no TLS)
OTEL_EXPORTER_OTLP_ENDPOINT=grpc://192.168.25.40:4317

# For secure gRPC (with TLS)
OTEL_EXPORTER_OTLP_ENDPOINT=grpcs://192.168.25.40:4317

# For HTTP OTLP
OTEL_EXPORTER_OTLP_ENDPOINT=http://192.168.25.40:4318/v1/traces
```

#### B. Force Insecure Mode
```bash
export OTEL_EXPORTER_OTLP_INSECURE=true
```

### 3. Tracing Backend Issues

**Symptoms:**
- No traces appearing in your tracing backend
- Connection timeouts
- Authentication errors

**Solutions:**

#### A. Verify Backend Configuration
- Check if your tracing backend (Jaeger, Zipkin, etc.) is running
- Verify the correct endpoint and port
- Check authentication requirements

#### B. Common Backend Endpoints
```bash
# Jaeger (gRPC)
OTEL_EXPORTER_OTLP_ENDPOINT=grpc://localhost:14250

# Jaeger (HTTP)
OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:14268/api/traces

# Zipkin
OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:9411/api/v2/spans

# Custom OTLP Collector
OTEL_EXPORTER_OTLP_ENDPOINT=grpc://localhost:4317
```

## Configuration Options

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `OTEL_EXPORTER_OTLP_ENDPOINT` | None | OTLP endpoint URL |
| `OTEL_EXPORTER_OTLP_INSECURE` | false | Use insecure connection (no TLS) |
| `OTEL_EXPORTER_OTLP_TIMEOUT` | 30 | Connection timeout in seconds |
| `OTEL_CONSOLE_EXPORTER` | false | Enable console output for debugging |
| `OTEL_SERVICE_NAME` | "ying" | Service name for traces |

### Application Configuration

```python
# In your config.py or environment
otel_exporter_otlp_endpoint: str | None = None
otel_exporter_otlp_timeout: int = 30
otel_exporter_otlp_insecure: bool = False
otel_console_exporter: bool = False
```

## Debugging Steps

### 1. Enable Console Exporter
```bash
export OTEL_CONSOLE_EXPORTER=true
```

This will output traces to the console, helping verify that tracing is working locally.

### 2. Check Application Logs
Look for these log messages:
```
INFO app.tracing: Added OTLP gRPC span exporter with endpoint: grpc://192.168.25.40:4317 (timeout: 30s, insecure: True)
INFO app.tracing: Added console span exporter for tracing
```

### 3. Monitor Network Traffic
```bash
# Monitor network connections
sudo tcpdump -i any port 4317

# Check if connections are being established
netstat -an | grep 4317
```

### 4. Test with Different Protocols
```bash
# Test gRPC
OTEL_EXPORTER_OTLP_ENDPOINT=grpc://192.168.25.40:4317 python scripts/test_otlp.py

# Test HTTP
OTEL_EXPORTER_OTLP_ENDPOINT=http://192.168.25.40:4318/v1/traces python scripts/test_otlp.py
```

## Performance Considerations

### 1. Batch Processing
The application uses `BatchSpanProcessor` which batches spans before sending them. This reduces network overhead but may cause delays in trace visibility.

### 2. Sampling
Consider implementing sampling for high-volume scenarios:
```python
# In setup_tracing()
sample_rate=0.1  # Only trace 10% of requests
```

### 3. Timeout Configuration
Adjust timeouts based on your network conditions:
```bash
export OTEL_EXPORTER_OTLP_TIMEOUT=60  # Increase for slow networks
```

## Integration with Tracing Backends

### Jaeger
```bash
# Start Jaeger (Docker)
docker run -d --name jaeger \
  -e COLLECTOR_OTLP_ENABLED=true \
  -p 16686:16686 \
  -p 4317:4317 \
  jaegertracing/all-in-one:latest

# Configure application
export OTEL_EXPORTER_OTLP_ENDPOINT=grpc://localhost:4317
export OTEL_EXPORTER_OTLP_INSECURE=true
```

### Zipkin
```bash
# Start Zipkin (Docker)
docker run -d --name zipkin \
  -p 9411:9411 \
  openzipkin/zipkin:latest

# Configure application
export OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:9411/api/v2/spans
```

### Custom OTLP Collector
```bash
# Configure application to send to your collector
export OTEL_EXPORTER_OTLP_ENDPOINT=grpc://your-collector:4317
export OTEL_EXPORTER_OTLP_INSECURE=true
```

## Getting Help

If you're still experiencing issues:

1. **Check the logs** for specific error messages
2. **Run the test script** with different configurations
3. **Verify network connectivity** to your tracing backend
4. **Test with a simple endpoint** like localhost first
5. **Check your tracing backend documentation** for specific requirements

## Example Working Configuration

```bash
# For local development with Jaeger
export OTEL_EXPORTER_OTLP_ENDPOINT=grpc://localhost:4317
export OTEL_EXPORTER_OTLP_INSECURE=true
export OTEL_CONSOLE_EXPORTER=true
export OTEL_SERVICE_NAME=ying-dev

# Start the application
python -m app.main
```

This configuration will:
- Send traces to local Jaeger instance
- Use insecure gRPC connection
- Output traces to console for debugging
- Set service name to "ying-dev"

## Testing Hierarchical Tracing

To test the hierarchical tracing functionality:

```bash
# Run the hierarchical tracing demonstration
python scripts/test_hierarchical_tracing.py

# This will show the proper parent-child span relationships:
# └── worker.run (root)
#     ├── ffmpeg.start
#     │   └── ffmpeg.read_stream
#     └── detection.process_window
#         ├── detection.recognize (shazam)
#         │   └── shazamio.recognize
#         └── detection.recognize (acoustid)
```
