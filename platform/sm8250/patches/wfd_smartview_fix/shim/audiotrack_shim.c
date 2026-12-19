// SPDX-License-Identifier: Apache-2.0
// Copyright (c) 2026
//
// Android 17 added a trailing const std::string& to the AudioTrack constructor.
// The Android 16 libremotedisplay_wfd.so calls the old constructor, so forward
// it with an empty libc++ string.
#include <stdbool.h>

void *at_ctor_a17(void *self, int stream, unsigned rate, int format, unsigned mask,
                  unsigned frames, int flags, const void *cbk, int notif, int session,
                  int transfer, const void *offload, const void *attr_source,
                  const void *attrs, bool no_reconnect, float max_speed, int device,
                  const void *str)
    __asm__("_ZN7android10AudioTrackC1E19audio_stream_type_tj14audio_format_t20audio_channel_mask_tj20audio_output_flags_tRKNS_2wpINS0_19IAudioTrackCallbackEEEi15audio_session_tNS0_13transfer_typeEPK20audio_offload_info_tRKNS_7content22AttributionSourceStateEPK18audio_attributes_tbfiRKNSt3__112basic_stringIcNSM_11char_traitsIcEENSM_9allocatorIcEEEE");

__attribute__((visibility("default")))
void *at_ctor_a16(void *self, int stream, unsigned rate, int format, unsigned mask,
                  unsigned frames, int flags, const void *cbk, int notif, int session,
                  int transfer, const void *offload, const void *attr_source,
                  const void *attrs, bool no_reconnect, float max_speed, int device)
    __asm__("_ZN7android10AudioTrackC1E19audio_stream_type_tj14audio_format_t20audio_channel_mask_tj20audio_output_flags_tRKNS_2wpINS0_19IAudioTrackCallbackEEEi15audio_session_tNS0_13transfer_typeEPK20audio_offload_info_tRKNS_7content22AttributionSourceStateEPK18audio_attributes_tbfi");

static const unsigned int empty_string[3] __attribute__((aligned(4))) = {0, 0, 0};

void *at_ctor_a16(void *self, int stream, unsigned rate, int format, unsigned mask,
                  unsigned frames, int flags, const void *cbk, int notif, int session,
                  int transfer, const void *offload, const void *attr_source,
                  const void *attrs, bool no_reconnect, float max_speed, int device) {
    return at_ctor_a17(self, stream, rate, format, mask, frames, flags, cbk, notif, session,
                       transfer, offload, attr_source, attrs, no_reconnect, max_speed, device,
                       empty_string);
}
