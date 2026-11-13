import 'dart:convert';
import 'package:flutter/material.dart';
import 'package:webview_flutter/webview_flutter.dart';

class VRMAvatarWidget extends StatefulWidget {
  final bool isSpeaking;
  final bool isListening;
  final bool isThinking;
  final String emotion; // 'neutral', 'happy', 'surprised', 'thinking', 'angry', 'sad'
  final String feeling; // 'professional', 'energetic', 'lethargic'
  final double lipSyncVolume;
  final String framing; // 'portrait', 'bust', 'full'
  final String? customModelUrl;
  final String? gesture;
  final int gestureTriggerId;
  final VoidCallback? onTap;
  final Function(bool isReady)? onReady;

  const VRMAvatarWidget({
    Key? key,
    this.isSpeaking = false,
    this.isListening = false,
    this.isThinking = false,
    this.emotion = 'neutral',
    this.feeling = 'professional',
    this.lipSyncVolume = 0.0,
    this.framing = 'portrait',
    this.customModelUrl,
    this.gesture,
    this.gestureTriggerId = 0,
    this.onTap,
    this.onReady,
  }) : super(key: key);

  @override
  State<VRMAvatarWidget> createState() => _VRMAvatarWidgetState();
}

class _VRMAvatarWidgetState extends State<VRMAvatarWidget> {
  WebViewController? _controller;
  bool _isEngineReady = false;

  @override
  void initState() {
    super.initState();
    _initWebView();
  }

  void _initWebView() {
    if (WebViewPlatform.instance == null) {
      debugPrint("VRM: WebViewPlatform.instance is null (e.g. in widget test environment)");
      return;
    }
    _controller = WebViewController()
      ..setJavaScriptMode(JavaScriptMode.unrestricted)
      ..setBackgroundColor(Colors.transparent)
      ..addJavaScriptChannel(
        'FlutterVRMChannel',
        onMessageReceived: (JavaScriptMessage message) {
          try {
            final data = jsonDecode(message.message);
            if (data['type'] == 'ready') {
              setState(() {
                _isEngineReady = true;
              });
              _syncAllProperties();
              widget.onReady?.call(true);
            }
          } catch (e) {
            debugPrint("VRM Channel parse error: $e");
          }
        },
      )
      ..setNavigationDelegate(
        NavigationDelegate(
          onPageFinished: (String url) {
            debugPrint("VRM 3D Engine Page Loaded: $url");
          },
          onWebResourceError: (WebResourceError error) {
            debugPrint("VRM WebResourceError: ${error.description}");
          },
        ),
      )
      ..loadFlutterAsset('assets/vrm/index.html');
  }

  @override
  void didUpdateWidget(covariant VRMAvatarWidget oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (!_isEngineReady || _controller == null) return;

    if (oldWidget.isSpeaking != widget.isSpeaking) {
      _controller!.runJavaScript("if (window.flutterVRM) window.flutterVRM.setSpeaking(${widget.isSpeaking});");
    }
    if (oldWidget.isListening != widget.isListening) {
      _controller!.runJavaScript("if (window.flutterVRM) window.flutterVRM.setListening(${widget.isListening});");
    }
    if (oldWidget.isThinking != widget.isThinking) {
      _controller!.runJavaScript("if (window.flutterVRM) window.flutterVRM.setThinking(${widget.isThinking});");
    }
    if (oldWidget.lipSyncVolume != widget.lipSyncVolume) {
      _controller!.runJavaScript("if (window.flutterVRM) window.flutterVRM.setLipSyncVolume(${widget.lipSyncVolume});");
    }
    if (oldWidget.emotion != widget.emotion) {
      _controller!.runJavaScript("if (window.flutterVRM) window.flutterVRM.setExpression('${widget.emotion}');");
    }
    if (oldWidget.feeling != widget.feeling) {
      _controller!.runJavaScript("if (window.flutterVRM) window.flutterVRM.setFeeling('${widget.feeling}');");
    }
    if (oldWidget.framing != widget.framing) {
      _controller!.runJavaScript("if (window.flutterVRM) window.flutterVRM.setCameraFraming('${widget.framing}');");
    }
    if (oldWidget.customModelUrl != widget.customModelUrl) {
      final url = (widget.customModelUrl != null && widget.customModelUrl!.isNotEmpty)
          ? widget.customModelUrl!
          : '../models/default_avatar.vrm';
      _controller!.runJavaScript("if (window.flutterVRM) window.flutterVRM.loadModelUrl('$url');");
    }
    if (oldWidget.gestureTriggerId != widget.gestureTriggerId &&
        widget.gesture != null &&
        widget.gesture!.isNotEmpty) {
      _controller!.runJavaScript(
          "if (window.flutterVRM) window.flutterVRM.triggerGesture('${widget.gesture}', 3.2);");
    }
  }

  void _syncAllProperties() {
    if (_controller == null) return;
    final customUrl = (widget.customModelUrl != null && widget.customModelUrl!.isNotEmpty)
        ? widget.customModelUrl!
        : '';
    _controller!.runJavaScript("""
      if (window.flutterVRM) {
        window.flutterVRM.setSpeaking(${widget.isSpeaking});
        window.flutterVRM.setListening(${widget.isListening});
        window.flutterVRM.setThinking(${widget.isThinking});
        window.flutterVRM.setLipSyncVolume(${widget.lipSyncVolume});
        window.flutterVRM.setExpression('${widget.emotion}');
        window.flutterVRM.setFeeling('${widget.feeling}');
        window.flutterVRM.setCameraFraming('${widget.framing}');
        if ('$customUrl'.length > 0) {
          window.flutterVRM.loadModelUrl('$customUrl');
        }
      }
    """);
  }

  @override
  Widget build(BuildContext context) {
    if (_controller == null) {
      return GestureDetector(
        onTap: widget.onTap,
        behavior: HitTestBehavior.opaque,
        child: Container(
          color: Colors.transparent,
          child: const Center(
            child: Icon(
              Icons.face_3_rounded,
              size: 48,
              color: Color(0xFF00F2FE),
            ),
          ),
        ),
      );
    }

    return GestureDetector(
      onTap: widget.onTap,
      behavior: HitTestBehavior.opaque,
      child: Stack(
        alignment: Alignment.center,
        children: [
          WebViewWidget(controller: _controller!),
          if (!_isEngineReady)
            const SizedBox(
              width: 32,
              height: 32,
              child: CircularProgressIndicator(
                strokeWidth: 2.5,
                valueColor: AlwaysStoppedAnimation<Color>(Color(0xFF00F2FE)),
              ),
            ),
        ],
      ),
    );
  }
}
