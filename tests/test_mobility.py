"""Le modèle d'équipements ne modifie ni la présence, ni les compteurs."""
from importlib.util import find_spec
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
import time
import unittest
from unittest.mock import Mock, patch

import numpy as np

from services.terminal import presence
from services.terminal.runtime import Lab
from services.terminal.schemas import Source
from services.vision import Capture, Engine, device
from services.vision.capture import sample_stream
from services.vision.mobility import Mobility


FRAME = np.zeros((360, 640, 3), np.uint8)


def detection(kind=0, confidence=.96, x=320, y=370):
    box = np.array([[[x, y, 70, 130, .01, .01, .01]]], np.float32)
    box[0, 0, 4 + kind] = confidence
    return box


class MobilityModel(unittest.TestCase):
    def test_no_implicit_model_no_remote_url(self):
        with patch("cv2.dnn.readNetFromONNX") as load, TemporaryDirectory() as root:
            valid = Path(root) / "site.onnx"
            valid.touch()
            for name in ("", "model.onnx", "https://example.invalid/site.onnx", str(valid) + ".bak",
                         str(Path(root) / "missing.onnx")):
                with patch.dict(os.environ, RIHLA_YOLO_ONNX=str(valid), RIHLA_MOBILITY_ONNX=name):
                    self.assertIsNone(Mobility.configured())
            load.assert_not_called()
            load.side_effect = RuntimeError("bad model")
            with patch.dict(os.environ, RIHLA_MOBILITY_ONNX=str(valid)):
                self.assertIsNone(Mobility.configured())

    def test_all_three_classes_stability_and_departure(self):
        for kind in range(3):
            net = Mock()
            net.forward.return_value = detection(kind)
            helper = Mobility(net)
            self.assertFalse(helper.observe(FRAME, False, .1))
            net.forward.assert_not_called()
            self.assertFalse(helper.observe(FRAME, True, 1))
            self.assertFalse(helper.observe(FRAME, True, 1.1))
            self.assertFalse(helper.observe(FRAME, True, 1.1))
            self.assertFalse(helper.observe(FRAME, True, 1.2))
            net.forward.return_value = detection(kind, x=333).transpose(0, 2, 1)
            self.assertTrue(helper.observe(FRAME, True, 1.6))
            self.assertFalse(helper.observe(FRAME, False, 1.8))
            self.assertFalse(helper.observe(FRAME, True, 2))

    def test_low_scores_padding_conflicts_gaps_and_scene_changes(self):
        uncertain = detection()
        uncertain[0, 0, 5] = .84
        for weak in (uncertain, detection(confidence=.7), detection(y=80), detection(x=10),
                     np.concatenate([detection(), detection(x=540)], axis=1)):
            net = Mock()
            helper = Mobility(net)
            net.forward.side_effect = [detection(), detection(), weak, detection(), detection(),
                                       detection(1), detection(1), detection(1), detection(1, x=510)]
            states = [helper.observe(FRAME, True, t) for t in (1, 1.4, 1.8, 2, 2.4, 2.8, 3.2, 5, 5.4)]
            self.assertFalse(any(states))
            self.assertIs(helper.net, net)

    def test_errors_disable_inference_for_this_connection(self):
        for bad in (ValueError(), RuntimeError(), detection(confidence=np.nan),
                    np.zeros((1, 84, 100)), np.ones((1, 7, 7)), detection(confidence=1.1)):
            net = Mock()
            net.forward.side_effect = [detection(), detection(), bad, detection()]
            helper = Mobility(net)
            for at in (1, 1.4, 1.8, 2.3):
                self.assertFalse(helper.observe(FRAME, True, at))
            self.assertIsNone(helper.net)
            self.assertEqual(net.forward.call_count, 3)

    @unittest.skipUnless(find_spec("onnx"), "Générateur ONNX facultatif")
    def test_real_opencv_dnn_without_trained_weights(self):
        from onnx import TensorProto, helper, numpy_helper, save

        # Réseau synthétique constant. Teste le contrat et le moteur, pas la précision.
        graph = helper.make_graph([
            helper.make_node("GlobalAveragePool", ["image"], ["pooled"]),
            helper.make_node("Conv", ["pooled", "weight", "bias"], ["boxes"], kernel_shape=[1, 1]),
            helper.make_node("Reshape", ["boxes", "axes"], ["detections"]),
        ], "test", [helper.make_tensor_value_info("image", TensorProto.FLOAT, [1, 3, 640, 640])],
            [helper.make_tensor_value_info("detections", TensorProto.FLOAT, [1, 7, 1])],
            initializer=[
                numpy_helper.from_array(np.zeros((7, 3, 1, 1), np.float32), "weight"),
                numpy_helper.from_array(detection(2).ravel(), "bias"),
                numpy_helper.from_array(np.array([1, 7, 1], np.int64), "axes"),
            ])
        model = helper.make_model(graph, ir_version=7, opset_imports=[helper.make_opsetid("", 12)])
        with TemporaryDirectory() as root:
            path = Path(root) / "test.onnx"
            save(model, path)
            with patch.dict(os.environ, RIHLA_MOBILITY_ONNX=str(path)):
                detector = Mobility.configured()
                self.assertIsNotNone(detector)
                self.assertEqual([detector.observe(FRAME, True, t) for t in (0, .35, .75)],
                                 [False, False, True])


class LiveOnly(unittest.TestCase):
    def test_corridor_does_not_load_detector(self):
        with patch.object(device, "sample_stream") as sample, patch("cv2.VideoCapture"), \
                patch.object(Mobility, "configured") as configured:
            device.main("usb", "corridor", "motion", "3", "2", "8")
            configured.assert_not_called()
            self.assertIsNone(sample.call_args.kwargs["mobility"])
            device.main("usb", "kiosk", "motion", "3", "2", "8")
            configured.assert_called_once()
            self.assertIs(sample.call_args.kwargs["mobility"], configured.return_value)

    def test_slow_optional_model_is_cut_off_without_losing_presence(self):
        video, helper, stop = Mock(), Mock(), Event()
        video.retrieve.return_value = True, FRAME
        helper.observe.return_value = True
        engine = Engine("kiosk")
        samples = []

        def receive(row):
            samples.append(row)
            if len(samples) >= 2:
                stop.set()

        with patch.object(engine, "process", side_effect=lambda *a, **k: dict(present=True, count=1)), \
                patch("services.vision.capture.monotonic", side_effect=[100, 100, 100, 101.1, 101.3]):
            sample_stream(video, engine, receive, 2, 8, stop, mobility=helper)
        self.assertEqual(helper.observe.call_count, 1)
        self.assertEqual(samples, [dict(present=True, count=1)] * 2)

    def test_group_resets_both_helpers_even_with_stale_results(self):
        video, helper, jersey, stop = Mock(), Mock(), Mock(), Event()
        video.get.return_value = 2
        video.retrieve.return_value = True, FRAME
        helper.observe.return_value = True
        jersey.sample.return_value = {"side": "team"}
        engine = Engine("kiosk")
        samples = []
        def receive(row):
            samples.append(row)
            stop.set()
        with patch.object(engine, "process", return_value=dict(present=True, count=2)):
            sample_stream(video, engine, receive, 2, 8, stop, mobility=helper, jersey=jersey)
        self.assertFalse(helper.observe.call_args.args[1])
        self.assertFalse(jersey.sample.call_args.args[1])
        self.assertEqual(samples, [dict(present=True, count=2)])

    def test_data_flow_does_not_change_the_original_counters(self):
        for role, playback in (("kiosk", False), ("corridor", False), ("kiosk", True)):
            video, helper, stop = Mock(), Mock(), Event()
            video.get.return_value = 2
            video.retrieve.return_value = True, FRAME
            helper.observe.return_value = True
            engine = Engine(role)
            expected = engine.process(FRAME)
            expected.update(present=True, count=1)
            samples = []

            def receive(row):
                samples.append(row)
                stop.set()

            with patch.object(engine, "process", return_value=expected.copy()):
                sample_stream(video, engine, receive, 2, 8, stop, playback=playback, mobility=helper)
            enabled = role == "kiosk" and not playback
            self.assertEqual(helper.observe.call_count, int(enabled))
            self.assertEqual(samples[0], {**expected, **({"comfort_hint": True} if enabled else {})})


class ComfortEvents(unittest.IsolatedAsyncioTestCase):
    async def test_only_present_on_the_right_kiosk_no_history_or_replay(self):
        lab = Lab()
        monitor = presence.Presence()
        request = Mock()
        request.app.state.presence = monitor
        self.enterContext(patch.object(presence, "lab", lab))
        # N'altérer ni l'horloge d'asyncio ni le temps écoulé des autres modules.
        clock = self.enterContext(patch("services.terminal.runtime.time", wraps=time)).monotonic
        clock.return_value = time.monotonic()
        self.enterContext(patch("services.vision.capture.monotonic", clock))
        # Source fictive sans démarrage de caméra ni modèle.
        with patch.object(Capture, "start"):
            lab.start(Source(source="usb", role="kiosk", kiosk="B01"))
        sensor = lab.captures["kiosk"][0]
        stream = presence.presence(request, "B01")
        self.addAsyncCleanup(stream.aclose)

        def send(delta, present=True, hint=False):
            clock.return_value += delta
            sample = dict(present=present, count=int(present), model="motion", entries=0,
                          exits=0, busy=False, comfort_hint=hint)
            sensor._send(sample)

        send(0, hint=True)
        self.assertEqual(await anext(stream), {"kiosk": "B01", "state": "unavailable"})
        send(.5)
        normal = {"kiosk": "B01", "state": "present"}
        self.assertEqual(await anext(stream), normal)
        send(.1, hint=True)
        self.assertEqual(await anext(stream), {**normal, "comfort_hint": True})
        self.assertNotIn("comfort_hint", str(lab.snapshot()))
        self.assertNotIn("comfort_hint", str(lab.latest))
        self.assertNotIn("comfort_hint", presence.presence_event(monitor, "B02"))
        lab.settings.comfort = False
        self.assertEqual(await anext(stream), normal)
        clock.return_value += 1.1
        lab.settings.comfort = True
        self.assertEqual(presence.presence_event(monitor, "B01"), normal)
        send(.1, hint=True)
        self.assertTrue(presence.presence_event(monitor, "B01")["comfort_hint"])
        send(.1, present=False, hint=True)
        self.assertEqual(presence.presence_event(monitor, "B01"), normal)
        lab.stop("kiosk")
        self.assertEqual(presence.presence_event(monitor, "B01"), {"kiosk": "B01", "state": "unavailable"})
