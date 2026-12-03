package dev.juniordev.flags;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.jackson.autoconfigure.JsonMapperBuilderCustomizer;
import org.springframework.context.annotation.Bean;
import tools.jackson.core.StreamReadFeature;

@SpringBootApplication
public class FeatureFlagsApplication {
    public static void main(String[] args) {
        SpringApplication.run(FeatureFlagsApplication.class, args);
    }

    @Bean
    JsonMapperBuilderCustomizer rejectDuplicateJsonKeys() {
        return builder -> builder.enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION);
    }
}
