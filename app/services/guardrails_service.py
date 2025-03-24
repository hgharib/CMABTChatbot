import logging
from pathlib import Path
from nemoguardrails import LLMRails, RailsConfig
from typing import Dict, Any, Optional, List
import asyncio
import nest_asyncio
import os
import json

# Apply nest_asyncio to allow nested event loops (needed for async in sync contexts)
nest_asyncio.apply()

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Get the directory of the current file
current_dir = Path(__file__).parent.parent
guardrails_dir = current_dir / "guardrails"

# Path to guardrails config - convert to string to avoid Path object issues
CONFIG_PATH = str(guardrails_dir)

# Log the current directory structure for debugging
logger.info(f"Current directory: {os.getcwd()}")
logger.info(f"Service file location: {__file__}")
logger.info(f"Computed guardrails path: {CONFIG_PATH}")

# Check if the config files exist
if os.path.exists(CONFIG_PATH):
    logger.info("Guardrails directory exists")
    config_yml_path = os.path.join(CONFIG_PATH, "config.yml")
    topics_co_path = os.path.join(CONFIG_PATH, "topics.co")
    
    if os.path.exists(config_yml_path):
        logger.info(f"config.yml exists at {config_yml_path}")
    else:
        logger.error(f"config.yml NOT FOUND at {config_yml_path}")
        
    if os.path.exists(topics_co_path):
        logger.info(f"topics.co exists at {topics_co_path}")
    else:
        logger.error(f"topics.co NOT FOUND at {topics_co_path}")
else:
    logger.error(f"Guardrails directory NOT FOUND at {CONFIG_PATH}")


class GuardrailsService:
    _instance = None
    _rails = None

    def __new__(cls):
        """Singleton pattern to ensure we only load the guardrails config once."""
        if cls._instance is None:
            cls._instance = super(GuardrailsService, cls).__new__(cls)
            cls._instance._initialize()
        return cls._instance

    def _initialize(self):
        """Initialize the guardrails configuration."""
        try:
            logger.info(f"Loading guardrails from {CONFIG_PATH}")
            
            # List all files in the guardrails directory for debugging
            logger.info("Files in guardrails directory:")
            for root, dirs, files in os.walk(CONFIG_PATH):
                for file in files:
                    logger.info(f"  - {os.path.join(root, file)}")
            
            # Create the config without the verbose parameter
            config = RailsConfig.from_path(
                config_path=CONFIG_PATH
            )
            
            # Log all the flows that were loaded
            if hasattr(config, 'colang_files'):
                logger.info(f"Loaded colang files: {config.colang_files}")
            if hasattr(config, 'yaml_files'):
                logger.info(f"Loaded YAML files: {config.yaml_files}")
                
            # Create the LLMRails instance with the config
            self._rails = LLMRails(config)
            
            # Log the flows and other configuration details
            if hasattr(config, 'flows'):
                logger.info(f"Loaded flows: {list(config.flows)}")
            
            logger.info("Guardrails loaded successfully")
            
        except Exception as e:
            logger.error(f"Error loading guardrails: {e}")
            self._rails = None

    def process_message(
        self,
        message: str,
        user_id: str = None,
        language: str = None,
        context: Dict[str, Any] = None,
    ) -> str:
        """
        Process a message through the guardrails.

        Args:
            message: The user message
            user_id: Optional user identifier for context tracking
            language: User's preferred language
            context: Additional context information

        Returns:
            The processed response as a string
        """
        try:
            if not self._rails:
                logger.warning("Guardrails not initialized, using fallback response")
                return self._fallback_response(message, language)

            # Prepare messages for guardrails
            messages = [{"role": "user", "content": message}]
            logger.info(f"Processing message: {message}")

            # Add history if provided
            if context and "history" in context:
                messages = context["history"] + messages
                logger.info(f"Added history to messages, total messages: {len(messages)}")

            # Process the message using the async-aware approach
            try:
                # Run the async method using the event loop
                logger.info(f"Calling guardrails with message: '{message}'")
                
                # First try the standard method with LLM streaming disabled for reliability
                response = asyncio.run(self._generate_async(messages))
                
                # Log the full response for debugging
                logger.info(f"Full response from guardrails: {json.dumps(response, default=str)}")

                # Extract the content from the response
                if isinstance(response, dict):
                    if 'content' in response:
                        content = response['content']
                        logger.info(f"Extracted content: {content}")
                        if not content or content.strip() == "":
                            # If content is empty, let's try the direct bot message generation
                            logger.warning("Empty response from guardrails, trying direct generation")
                            return self._generate_direct_response(message, language)
                        return content
                    else:
                        # Try to find message content in a different format
                        if 'assistant' in response:
                            content = response['assistant']
                            logger.info(f"Extracted assistant content: {content}")
                            if content and isinstance(content, str) and content.strip() != "":
                                return content
                        
                        # For newer NeMo versions that might use a different structure
                        if 'messages' in response and len(response['messages']) > 0:
                            # Get the last message which should be the response
                            last_msg = response['messages'][-1]
                            if isinstance(last_msg, dict) and 'content' in last_msg:
                                content = last_msg['content']
                                logger.info(f"Extracted content from messages array: {content}")
                                if content and content.strip() != "":
                                    return content
                                
                        logger.warning(f"No content found in response: {response}, trying direct generation")
                        return self._generate_direct_response(message, language)
                elif isinstance(response, str):
                    if not response or response.strip() == "":
                        logger.warning("Empty string response, trying direct generation")
                        return self._generate_direct_response(message, language)
                    logger.info(f"String response: {response}")
                    return response
                else:
                    logger.warning(f"Unexpected response format: {type(response)}, trying direct generation")
                    return self._generate_direct_response(message, language)

            except Exception as e:
                logger.error(f"Error in generate method: {e}")
                return self._generate_direct_response(message, language)

        except Exception as e:
            logger.error(f"Error in guardrails processing: {e}")
            return self._fallback_response(message, language)

    async def _generate_async(self, messages):
        """Asynchronous wrapper for the generate method"""
        try:
            # Use the async version of generate
            logger.info(f"Calling generate_async with {len(messages)} messages")
            response = await self._rails.generate_async(messages=messages)
            logger.info(f"Received async response type: {type(response)}")
            return response
        except Exception as e:
            logger.error(f"Error in async generate: {e}")
            raise
            
    def _generate_direct_response(self, message: str, language: str = None) -> str:
        """Generate a direct response without using the full guardrails flow.
        This is a backup method when the standard flow doesn't work."""
        try:
            # Check if the message seems to be a greeting
            greeting_terms = ["hello", "hi", "hey", "greetings", "good morning", 
                             "good afternoon", "good evening", "howdy"]
            
            # Convert message to lowercase for case-insensitive matching
            message_lower = message.lower()
            
            # Check for greetings
            if any(term in message_lower for term in greeting_terms):
                logger.info("Detected greeting, returning direct greeting response")
                if not language or language == "en":
                    return "Hello! I'm Wizzard, your assistant for CMA Beirut Terminal. How can I help you today?"
                elif language == "ar":
                    return "مرحباً! أنا ويزارد، مساعدك لمحطة سي إم إيه بيروت. كيف يمكنني مساعدتك اليوم؟"
                elif language == "fr":
                    return "Bonjour! Je suis Wizzard, votre assistant pour le terminal CMA Beyrouth. Comment puis-je vous aider aujourd'hui?"
            
            # Check for identity questions
            identity_terms = ["name", "who are you", "what are you", "introduce"]
            if any(term in message_lower for term in identity_terms):
                logger.info("Detected identity question, returning direct identity response")
                return "My name is Wizzard. I'm the virtual assistant for CMA Beirut Terminal, here to help with your inquiries!"
            
            # If we can't determine a specific direct response, use the fallback
            return self._fallback_response(message, language)
            
        except Exception as e:
            logger.error(f"Error in direct response generation: {e}")
            return self._fallback_response(message, language)

    def _fallback_response(self, message: str, language: str = None) -> str:
        """Provide a fallback response when guardrails fail."""
        # Default to English
        if not language or language == "en":
            return "I'm Wizzard, your assistant for CMA Beirut Terminal. How can I help you today?"
        elif language == "ar":
            return "أنا ويزارد، مساعدك لمحطة سي إم إيه بيروت. كيف يمكنني مساعدتك اليوم؟"
        elif language == "fr":
            return "Je suis Wizzard, votre assistant pour le terminal CMA Beyrouth. Comment puis-je vous aider aujourd'hui?"
        else:
            return "I'm Wizzard, your assistant for CMA Beirut Terminal. How can I help you today?"

    def register_actions(self, actions: Dict[str, callable]):
        """Register custom actions for the guardrails to use."""
        if self._rails:
            for name, func in actions.items():
                self._rails.register_action(name, func)
                logger.info(f"Registered action: {name}")
