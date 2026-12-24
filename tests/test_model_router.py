import unittest

from gayb.model_router import ModelRouter, ModelUnavailableError, infer_role


class ModelRouterTest(unittest.TestCase):
    def setUp(self):
        self.router = ModelRouter()

    def test_identifies_specialized_models(self):
        self.assertEqual(infer_role("Whisper Small Q8_0"), "speech_to_text")
        self.assertEqual(infer_role("Nomic Embed Text v1.5"), "embeddings")
        self.assertEqual(infer_role("Qwen3VL-2B-Instruct-Q8_0"), "vision")
        self.assertEqual(infer_role("GPT-OSS 20B"), "reasoning")
        self.assertEqual(infer_role("Qwen3.5 4B"), "conversation")

    def test_conversation_never_selects_whisper_or_nomic(self):
        with self.assertRaises(ModelUnavailableError):
            self.router.select(
                "conversation",
                ["whisper-small", "nomic-embed-text", "ggml-model-q5_k"],
            )

    def test_reasoning_prefers_specialized_model(self):
        selected = self.router.select(
            "reasoning",
            ["qwen3.5:4b", "gpt-oss:20b", "deepseek-r1:1.5b"],
        )
        self.assertEqual(selected, "gpt-oss:20b")

    def test_vision_requires_a_vision_model(self):
        with self.assertRaises(ModelUnavailableError):
            self.router.select("vision", ["qwen3.5:4b"])
        self.assertEqual(
            self.router.select("vision", ["qwen3.5:4b", "qwen3vl:2b"]),
            "qwen3vl:2b",
        )

    def test_custom_role_can_identify_unknown_model(self):
        router = ModelRouter({"ggml-model-q5_k": "conversation"})
        self.assertEqual(router.select("conversation", ["ggml-model-q5_k"]), "ggml-model-q5_k")

    def test_unknown_task_is_rejected(self):
        with self.assertRaises(ValueError):
            self.router.select("unknown-task", ["qwen3.5:4b"])


if __name__ == "__main__":
    unittest.main()
