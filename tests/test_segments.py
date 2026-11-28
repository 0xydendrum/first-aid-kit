import unittest
from types import SimpleNamespace as NS

from firstaid import rows as R


def state(completion, tokens=None):
    lp = NS(content=[NS(token=t) for t in tokens]) if tokens is not None else None
    return NS(output=NS(completion=completion, choices=[NS(logprobs=lp)]))


class TestSegments(unittest.TestCase):
    def test_last_text_segment_is_the_reply(self):
        toks = ["3 x 18 = 54.", "\n", "Answer", ": A", "<|end_message|>", "<|message_model|>", "<|content_text|>",
                "ANSWER", ":", " A", "<|end_message|>", "<|content_model_end_sampling|>"]
        self.assertEqual(R._text(state("3 x 18 = 54.\nAnswer: AANSWER: A", toks)), ("ANSWER: A", 2))

    def test_single_segment_and_no_logprobs_keep_the_completion(self):
        self.assertEqual(R._text(state("ANSWER: B", ["ANSWER", ": B", "<|end_message|>"])), ("ANSWER: B", 1))
        self.assertEqual(R._text(state("ANSWER: B")), ("ANSWER: B", 1))


if __name__ == "__main__":
    unittest.main()
