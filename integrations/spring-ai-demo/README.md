# Spring AI Demo Project

This is a Spring Boot 3.x demo project showing how to integrate with NexaSight.

## Quick Start

```bash
cd integrations/spring-ai-demo
./mvnw spring-boot:run
```

## Configuration (application.yml)

```yaml
spring:
  ai:
    openai:
      base-url: http://nexasight-bridge:8000
      api-key: ${SPRING_AI_API_KEY}
      chat:
        options:
          model: qwen-vl-max-via-nexasight
          temperature: 0.3
```

## Java Example

```java
@RestController
class AskController {
    private final ChatClient client;
    AskController(ChatClient.Builder builder) {
        this.client = builder.defaultSystem("你是 NexaSight 接入的企业助手").build();
    }
    @GetMapping("/ask")
    String ask(@RequestParam String q) {
        return client.prompt().user(q).call().content();
    }
}
```
