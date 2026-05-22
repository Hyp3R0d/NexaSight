// Copyright 2025 ZTE Corporation. All Rights Reserved.
// Licensed under the Apache License, Version 2.0.
package nexasight.demo;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.SimpleLoggerAdvisor;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.chat.client.advisor.QuestionAnswerAdvisor;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/**
 * 示例: 用 NexaSight (作为 OpenAI 兼容 LLM provider) + 本地 PgVector 跑 RAG.
 *
 * 启动:
 *   1. NexaSight 端 `uvicorn app.adapters.openai_compat:app --port 8000`.
 *   2. Spring Boot 端 `./mvnw spring-boot:run`.
 *   3. 访问 `curl 'http://localhost:8080/ask?q=2025+第三季度销售复盘'`.
 */
@RestController
public class NexaAdvisorController {

    private final ChatClient chat;

    public NexaAdvisorController(ChatClient.Builder builder, VectorStore store) {
        this.chat = builder
            .defaultSystem("你是 NexaSight 接入的企业 RAG 助手, 严格基于检索资料作答.")
            .defaultAdvisors(
                new QuestionAnswerAdvisor(store, SearchRequest.defaults().withTopK(5)),
                new SimpleLoggerAdvisor()
            )
            .build();
    }

    @GetMapping("/ask")
    public String ask(@RequestParam String q) {
        return chat.prompt()
                   .user(q)
                   .call()
                   .content();
    }
}
