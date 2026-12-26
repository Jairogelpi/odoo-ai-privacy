Applies the policies of `ai_privacy_guard` to the native AI of Odoo Enterprise, without changing how it is used.

* **Everything that leaves**: records, emails and notes of the chatter, prompts, results of tools and embeddings are protected before they reach the provider.
* **Everything that returns**: tokens in the answers, and in the arguments of the tools, are restored with the access rights of the user.
* **Searches**: the AI cannot filter, sort or group by a blocked field, as the records found would reveal its value.
* **Files**: PDFs and images are not sent by default, as their content cannot be checked.
* **Tools that write**: tokens are restored before the record is created or updated.
* **MCP server**: what external clients ask for goes through the same policies, and is recorded in the audit log with its own source.
* **Custom models**: use Anthropic, Mistral, Groq, OpenRouter, Ollama, vLLM or any other service compatible with OpenAI in the agents of Odoo.
