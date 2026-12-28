// Live video of one camera over WebRTC, the way Home Assistant offers it. Nothing is recorded here.
export class Live {
  // conn: gives the connection of Home Assistant, say: takes a short text, empty when the picture runs
  constructor(video, conn, say) {
    this.video = video; this.conn = conn; this.say = say; this.entity = null; this.fails = 0;
    video.muted = true; video.onplaying = () => { if (this.pc) this.say(''); };
    // Out of sight it stops, unless the picture floats over other windows
    this.seen = () => { if (!this.entity) return; if (document.hidden && document.pictureInPictureElement !== video) this.close(); else this.start(); };
  }
  open(entity) { if (entity === this.entity) return; this.stop(); this.entity = entity; this.fails = 0; document.addEventListener('visibilitychange', this.seen); this.watch = setInterval(() => this.check(), 3000); this.start(); }
  stop() { this.entity = null; clearInterval(this.watch); document.removeEventListener('visibilitychange', this.seen); this.close(); this.video.srcObject = null; }
  // Frames are counted: the time of a stream goes on even when the picture stands still
  check() {
    if (!this.pc) return; const v = this.video, q = v.getVideoPlaybackQuality && v.getVideoPlaybackQuality(), at = q ? q.totalVideoFrames : v.currentTime;
    if (at !== this.last && v.videoWidth) { this.last = at; this.moved = Date.now(); this.fails = 0; this.say(''); if (v.paused && document.pictureInPictureElement !== v) v.play().catch(() => {}); } else if (Date.now() - this.moved > 20000) this.again();
  }
  again() { if (!this.entity || this.retry) return; this.close(); this.fails++; this.say(this.fails > 3 ? 'No live picture. Trying again…' : 'Connecting…'); this.retry = setTimeout(() => { this.retry = null; this.start(); }, Math.min(2000 * this.fails, 15000)); }
  async start() {
    if (!this.entity || this.pc || this.run || this.retry) return; if (typeof RTCPeerConnection === 'undefined') { this.say('This browser cannot show live video'); return; }
    const run = this.run = {}, conn = this.conn(), entity_id = this.entity, live = () => this.run === run; this.moved = Date.now(); this.last = -1; this.say('Connecting…');
    try {
      const conf = await conn.sendMessagePromise({ type: 'camera/webrtc/get_client_config', entity_id }); if (!live()) return;
      const pc = this.pc = new RTCPeerConnection(conf.configuration), stream = new MediaStream(); let session, mine = [], early = [], linked = false;
      const send = (c) => conn.sendMessagePromise({ type: 'camera/webrtc/candidate', entity_id, session_id: session, candidate: c }).catch(() => {}), add = (c) => pc.addIceCandidate(c.sdpMid || c.sdpMLineIndex != null ? c : { candidate: c.candidate, sdpMid: '0' }).catch(() => {});
      if (conf.dataChannel) pc.createDataChannel(conf.dataChannel);
      pc.onicecandidate = (e) => { if (e.candidate && e.candidate.candidate) { if (session) send(e.candidate.toJSON()); else mine.push(e.candidate.toJSON()); } };
      pc.ontrack = (e) => { if (!live()) return; stream.addTrack(e.track); if (e.track.kind === 'video') { this.video.srcObject = stream; this.video.play().catch(() => {}); } };
      pc.oniceconnectionstatechange = () => { if (!live()) return; const s = pc.iceConnectionState; if (s === 'connected' || s === 'completed') { linked = true; clearTimeout(this.link); } if (s === 'failed') this.again(); };
      pc.addTransceiver('audio', { direction: 'recvonly' }); pc.addTransceiver('video', { direction: 'recvonly' }); await pc.setLocalDescription(await pc.createOffer()); if (!live()) return;
      const off = await conn.subscribeMessage(async (m) => {
        if (!live()) return;
        if (m.type === 'session') { session = m.session_id; mine.forEach(send); mine = []; } else if (m.type === 'candidate') { if (early) early.push(m.candidate); else add(m.candidate); } else if (m.type === 'error') this.again();
        // The way between browser and camera is found within some seconds or not at all
        else if (m.type === 'answer' && pc.signalingState === 'have-local-offer') { try { await pc.setRemoteDescription({ type: 'answer', sdp: m.answer }); (early || []).forEach(add); early = null; if (live() && !linked) this.link = setTimeout(() => { if (live() && !linked) this.again(); }, 10000); } catch (e) { if (live()) this.again(); } }
      }, { type: 'camera/webrtc/offer', entity_id, offer: pc.localDescription.sdp }, { resubscribe: false });
      if (live()) this.off = off; else Promise.resolve(off()).catch(() => {});
    } catch (e) { if (live()) this.again(); }
  }
  close() { this.run = null; clearTimeout(this.link); clearTimeout(this.retry); this.retry = null; if (this.off) { Promise.resolve().then(this.off).catch(() => {}); this.off = null; } if (this.pc) { this.pc.close(); this.pc = null; } }
}
