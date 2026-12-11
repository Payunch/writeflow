import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
ROOT_DIR = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from scripts import export_dataset, finetune_coedit  # noqa: E402
from desktop.windows import coedit_server  # noqa: E402


class TestCoeditPipeline(unittest.TestCase):
    def test_validate_and_filter_rows_deduplicates_and_drops_invalid(self):
        rows = [
            {"input": "Fix grammar: teh cat", "output": "the cat", "mode": "fluent", "source": "user"},
            {"input": "Fix grammar: teh cat", "output": "the cat", "mode": "fluent", "source": "user"},
            {"input": "Same text", "output": "Same text", "mode": "fluent"},
            {"input": "Missing output"},
            {"input": "", "output": "nonempty"},
        ]
        valid, stats = finetune_coedit.validate_and_filter_rows(rows)
        self.assertEqual(len(valid), 1)
        self.assertEqual(stats["kept"], 1)
        self.assertEqual(stats["skipped_duplicates"], 1)
        self.assertEqual(stats["skipped_identity"], 1)
        self.assertEqual(stats["skipped_missing_fields"], 2)

    def test_split_train_eval_is_deterministic_and_non_empty(self):
        rows = [
            {"input": f"in {i}", "output": f"out {i}", "mode": "fluent", "source": "test"}
            for i in range(20)
        ]
        train_a, val_a = finetune_coedit.split_train_eval(rows, val_split=0.2, seed=42)
        train_b, val_b = finetune_coedit.split_train_eval(rows, val_split=0.2, seed=42)
        self.assertEqual(train_a, train_b)
        self.assertEqual(val_a, val_b)
        self.assertEqual(len(val_a), 4)
        self.assertEqual(len(train_a), 16)

    def test_finetune_dry_run_cli_succeeds_on_valid_jsonl(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_file = Path(tmp) / "dataset.jsonl"
            records = [
                {"input": f"Fix: errr {i}", "output": f"fixed {i}", "mode": "fluent", "source": "unit"}
                for i in range(6)
            ]
            data_file.write_text(
                "\n".join(json.dumps(r) for r in records) + "\n",
                encoding="utf-8",
            )
            proc = subprocess.run(
                [
                    sys.executable,
                    str(BACKEND_DIR / "scripts" / "finetune_coedit.py"),
                    "--data",
                    str(data_file),
                    "--dry-run",
                    "--val-split",
                    "0.2",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            summary = json.loads(proc.stdout)
            self.assertEqual(summary["filter_stats"]["kept"], 6)
            self.assertEqual(summary["train"]["count"], 5)
            self.assertEqual(summary["validation"]["count"], 1)

    def test_export_dataset_scrubs_pii_and_shares_prefixes(self):
        scrubbed = export_dataset.scrub_pii(
            "Email me at test@example.com or visit https://writeflow.example/a or call 415-555-0199."
        )
        self.assertNotIn("test@example.com", scrubbed)
        self.assertNotIn("https://writeflow.example/a", scrubbed)
        self.assertNotIn("415-555-0199", scrubbed)
        for mode, prefix in coedit_server.COEDIT_PREFIXES.items():
            self.assertEqual(export_dataset._PREFIX_BY_MODE.get(mode), prefix)

    def test_coedit_server_resolves_lora_adapter_and_base_model(self):
        with tempfile.TemporaryDirectory() as tmp:
            lora_dir = Path(tmp) / "coedit-lora"
            lora_dir.mkdir()
            (lora_dir / "adapter_config.json").write_text(
                json.dumps({"base_model_name_or_path": "grammarly/coedit-base"}),
                encoding="utf-8",
            )
            base_id, resolved_dir = coedit_server.resolve_model_config(
                model_env="",
                lora_dir_env="",
                default_lora_dir=lora_dir,
            )
            self.assertEqual(base_id, "grammarly/coedit-base")
            self.assertEqual(resolved_dir, lora_dir)

            # Opt-out via env var disables adapter and returns default base model
            base_off, dir_off = coedit_server.resolve_model_config(
                model_env="",
                lora_dir_env="off",
                default_lora_dir=lora_dir,
            )
            self.assertEqual(base_off, coedit_server.DEFAULT_MODEL_ID)
            self.assertIsNone(dir_off)

            # Explicit model override wins over adapter base_model_name_or_path
            base_override, dir_override = coedit_server.resolve_model_config(
                model_env="grammarly/coedit-xl",
                lora_dir_env=str(lora_dir),
                default_lora_dir=lora_dir,
            )
            self.assertEqual(base_override, "grammarly/coedit-xl")
            self.assertEqual(dir_override, lora_dir)


if __name__ == "__main__":
    unittest.main()
