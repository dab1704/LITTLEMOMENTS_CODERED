"""DRAFT scripted replies — Debangshu and Shreyas must approve before shipping.

No generated text, diagnosis, monitoring scores, transcripts or case updates.
"""
REVIEW_STATUS = 'awaiting_debangshu_and_shreyas'
REPLIES = {
    'reply_tired': 'That sounds tiring. Thank you for sharing how today has felt.',
    'reply_worried': 'Thank you for telling me what has been on your mind.',
    'reply_low_mood': 'Today sounds difficult. Thank you for sharing that with me.',
    'reply_overwhelmed': 'It sounds like a lot to carry today. Thank you for telling me.',
    'reply_alone': 'Thank you for sharing that you have been feeling alone.',
    'reply_feeding': 'Thank you for telling me how feeding has been going.',
    'reply_physical': 'Thank you for telling me about the discomfort you are experiencing.',
    'reply_positive': 'Thank you for sharing a better moment from your day.',
    'reply_neutral': 'Thank you for telling me about your day.',
    'reply_unclear': "I couldn't quite hear that. Could we try once more somewhere quiet?",
    'reply_help': 'If you need help right now, tap Help.',
}
TOPIC_REPLIES = {name: 'reply_' + name for name in ('tired', 'worried', 'low_mood', 'overwhelmed', 'alone', 'physical', 'positive', 'neutral', 'unclear')}
TOPIC_REPLIES['baby_feeding'] = 'reply_feeding'


def reply_for(intent, gate_level):
    # A concern from either source must already have been combined by the owner.
    # This function selects copy only. It never computes or changes severity.
    if gate_level in ('EMERGENCY', 'REFER'):
        return 'reply_help'
    if gate_level not in ('ROUTINE', 'MONITOR'):
        return 'reply_unclear'
    if gate_level == 'MONITOR' and intent == 'positive':
        return 'reply_neutral'
    return TOPIC_REPLIES.get(intent, 'reply_unclear')
