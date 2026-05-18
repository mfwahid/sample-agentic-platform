"""Converter for Strands streaming events to platform streaming types.

Reuses the same conversion logic as the base StrandsStreamingConverter
from the agentic_chat agent, since Strands event format is consistent.
"""

import logging
from typing import List, Dict, Any

from agentic_platform.core.models.streaming_models import (
    StreamEvent, StartEvent, TextDeltaEvent, ContentBlockStart,
    ContentBlockEnd, ErrorEvent, DoneEvent,
    ToolCallEvent, ToolCallDeltaEvent, ToolResultEvent
)
from agentic_platform.core.models.memory_models import ToolCall, ToolResult, TextContent

logger = logging.getLogger(__name__)


class CreditBureauStreamingConverter:
    """Converts Strands streaming chunks to platform streaming events for Credit Bureau Agent."""

    def __init__(self, session_id: str):
        """Initialize the converter."""
        self.session_id = session_id

    def convert_event(self, event: Dict[str, Any]) -> List[StreamEvent]:
        """Convert a single streaming event."""
        if 'messageStart' in event:
            return [StartEvent(session_id=self.session_id)]
        elif 'contentBlockStart' in event:
            start_data = event['contentBlockStart'].get('start', {})
            is_tool_call = 'toolUse' in start_data
            if is_tool_call:
                tool_use = start_data['toolUse']
                tool_call = ToolCall(
                    name=tool_use.get('name', ''),
                    arguments={},
                    id=tool_use.get('toolUseId', '')
                )
                return [ContentBlockStart(
                    session_id=self.session_id,
                    content_type="tool_call",
                    content_block={"toolCall": tool_call.model_dump()}
                )]
            else:
                return [ContentBlockStart(
                    session_id=self.session_id,
                    content_type="text",
                    content_block={"text": ""}
                )]
        elif 'contentBlockDelta' in event:
            delta = event['contentBlockDelta'].get('delta', {})
            if 'text' in delta:
                return [TextDeltaEvent(
                    session_id=self.session_id,
                    text=delta['text']
                )]
            elif 'toolUse' in delta:
                input_delta = delta['toolUse'].get('input', '')
                return [ToolCallDeltaEvent(
                    session_id=self.session_id,
                    arguments_delta=input_delta
                )]
            return []
        elif 'contentBlockStop' in event:
            return [ContentBlockEnd(
                session_id=self.session_id,
                text=""
            )]
        elif 'messageStop' in event:
            stop_reason = event['messageStop'].get('stopReason', 'end_turn')
            return [DoneEvent(
                session_id=self.session_id,
                metadata={"stop_reason": stop_reason}
            )]
        return []

    def convert_message(self, message: Dict[str, Any]) -> List[StreamEvent]:
        """Convert a complete message to events."""
        events = []

        if message.get('role') == 'user':
            content = message.get('content', [])
            for content_item in content:
                if 'toolResult' in content_item:
                    tool_result_data = content_item['toolResult']
                    tool_result = ToolResult(
                        id=tool_result_data.get('toolUseId', ''),
                        content=[TextContent(text=item.get('text', '')) for item in tool_result_data.get('content', [])],
                        isError=tool_result_data.get('status') != 'success'
                    )
                    events.append(ToolResultEvent(
                        session_id=self.session_id,
                        tool_result=tool_result
                    ))

        elif message.get('role') == 'assistant':
            content = message.get('content', [])
            for content_item in content:
                if 'toolUse' in content_item:
                    tool_use = content_item['toolUse']
                    tool_call = ToolCall(
                        name=tool_use.get('name', ''),
                        arguments=tool_use.get('input', {}),
                        id=tool_use.get('toolUseId', '')
                    )
                    events.append(ToolCallEvent(
                        session_id=self.session_id,
                        tool_call=tool_call
                    ))

        return events

    def convert_chunks_to_events(self, chunk: Dict[str, Any]) -> List[StreamEvent]:
        """Convert Strands streaming chunk to platform streaming events."""
        try:
            if 'event' in chunk:
                return self.convert_event(chunk['event'])
            elif 'message' in chunk:
                return self.convert_message(chunk['message'])
            else:
                return []
        except Exception as e:
            logger.error(f"Error converting credit bureau stream chunk: {e}")
            return [ErrorEvent(
                session_id=self.session_id,
                error=f"Error processing event: {str(e)}"
            )]
