"""
LangGraph Diagram Generator for ServicQ Chatbot
Generates Mermaid.js diagrams to visualize the chatbot flow
"""
import os
from datetime import datetime
from typing import List, Dict, Any


class LangGraphDiagram:
    """Generate Mermaid.js diagrams for LangGraph chatbot flows"""
    
    def __init__(self, output_dir: str = None):
        """
        Initialize the diagram generator
        
        Args:
            output_dir: Directory to save diagram files. Defaults to current directory.
        """
        if output_dir is None:
            output_dir = os.path.dirname(os.path.abspath(__file__))
        self.output_dir = output_dir
        self.diagram_content = ""
        self.flow_name = ""
    
    def generate_chatbot_flow_diagram(self) -> str:
        """
        Generate Mermaid.js diagram for the chatbot flow
        
        Returns:
            Mermaid.js diagram as string
        """
        diagram = """
```
mermaid
flowchart TD
    subgraph INPUT["User Input"]
        A[User sends message]
    end
    
    subgraph PROCESS["Message Processing"]
        B[Check Login Status]
        C{Logged In?}
        D[Get User Info]
    end
    
    subgraph LLM["LLM Processing"]
        E[LLM analyzes message]
        F{Should call tool?}
        G[Direct Response]
        H[Tool Call: login_tool]
        I[Tool Call: get_my_tickets_tool]
        J[Tool Call: get_ticket_status_tool]
        K[Tool Call: create_ticket_tool]
    end
    
    subgraph TOOLS["Tool Execution"]
        L[Execute Tools]
        M{Login Tool?}
        N[Execute Login API]
        O{Check Authentication}
        P[Execute with Token]
        Q[Store Result in State]
    end
    
    subgraph RESPONSE["Response Generation"]
        R[Process Tool Result]
        S[Check Result Type]
        T{Login Success?}
        U[Tickets Data?]
        V[Single Ticket?]
        W[Created Ticket?]
        X[Generate LLM Response]
        Y[Use Direct Response]
    end
    
    subgraph OUTPUT["Final Output"]
        Z[Return Response to User]
    end
    
    A --> B
    B --> C
    C -->|Yes| D
    C -->|No| E
    D --> E
    E --> F
    F -->|No| G
    F -->|Yes| H
    F -->|Yes| I
    F -->|Yes| J
    F -->|Yes| K
    G --> R
    H --> L
    I --> L
    J --> L
    K --> L
    L --> M
    M -->|Yes| N
    M -->|No| O
    N --> Q
    O -->|Authenticated| P
    O -->|Not Authenticated| Q
    P --> Q
    Q --> R
    R --> S
    S -->|Login| T
    S -->|Tickets| U
    S -->|Single Ticket| V
    S -->|Created| W
    T -->|Yes| X
    T -->|No| X
    U --> X
    V --> X
    W --> X
    X --> Y
    Y --> Z
```
"""
        return diagram
    
    def generate_tool_flow_diagram(self) -> str:
        """
        Generate Mermaid.js diagram for tool execution flow
        
        Returns:
            Mermaid.js diagram as string
        """
        diagram = """
```
mermaid
flowchart LR
    subgraph TOOL_DECISION["Tool Decision"]
        A[LLM decides to call tool]
        B[Extract tool name and args]
    end
    
    subgraph LOGIN_FLOW["Login Flow"]
        C[Execute login_tool]
        D[Call Login API]
        E{Success?}
        F[Create Session]
        G[Return success message]
        H[Return error message]
    end
    
    subgraph TICKET_FLOW["Ticket Operations Flow"]
        I[Check authentication]
        J{Authenticated?}
        K[Get token from session]
        L[Call respective API]
        M{Success?}
        N[Return tickets/ticket data]
        O[Return error message]
    end
    
    A --> B
    B --> C
    B --> I
    
    C --> D
    D --> E
    E -->|Yes| F
    E -->|No| H
    F --> G
    
    I --> J
    J -->|Yes| K
    J -->|No| O
    K --> L
    L --> M
    M -->|Yes| N
    M -->|No| O
```
"""
        return diagram
    
    def generate_state_diagram(self) -> str:
        """
        Generate Mermaid.js diagram for ChatState
        
        Returns:
            Mermaid.js diagram as string
        """
        diagram = """
```
mermaid
classDiagram
    class ChatState {
        +List~BaseMessage~ messages
        +str session_id
        +bool is_logged_in
        +Optional~Dict~ user_info
        +Optional~Dict~ tool_result
        +Optional~str pending_action
        +Optional~str response
    }
    
    class ToolResult {
        +bool success
        +str message
        +Optional~Dict~ user
        +Optional~str token
        +Optional~List~ tickets
        +Optional~Dict~ ticket
        +bool needs_token
    }
    
    ChatState --> ToolResult : tool_result
```
"""
        return diagram
    
    def generate_api_response_diagram(self) -> str:
        """
        Generate Mermaid.js diagram for API response handling
        
        Returns:
            Mermaid.js diagram as string
        """
        diagram = """
```
mermaid
flowchart TD
    subgraph API_RESPONSES["API Response Handling"]
        A[API Response Received]
        B{Status Code = 200?}
        C{success = true?}
        D[Extract data from response]
        E[Handle error]
    end
    
    subgraph LOGIN_RESPONSE["Login Response"]
        F[Get user info]
        G[Get access_token]
        H[Create session]
        I[Return success with user]
    end
    
    subgraph TICKETS_RESPONSE["Tickets Response"]
        J[Get tickets array]
        K[Get count]
        L[Format tickets for LLM]
    end
    
    subgraph TICKET_RESPONSE["Single Ticket Response"]
        M[Get ticket object]
        N[Extract ticket_no]
        O[Format ticket for LLM]
    end
    
    subgraph CREATE_RESPONSE["Create Ticket Response"]
        P[Get created ticket]
        Q[Extract ticket_no]
        R[Return success message]
    end
    
    A --> B
    B -->|No| E
    B -->|Yes| C
    C -->|No| E
    C -->|Yes| D
    D --> F
    D --> J
    D --> M
    D --> P
    
    F --> G
    G --> H
    H --> I
    
    J --> K
    K --> L
    
    M --> N
    N --> O
    
    P --> Q
    Q --> R
```
"""
        return diagram
    
    def save_diagram(self, content: str, filename: str = None) -> str:
        """
        Save diagram to file
        
        Args:
            content: Mermaid.js diagram content
            filename: Optional filename. If not provided, generates based on timestamp.
        
        Returns:
            Path to saved file
        """
        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"langgraph_diagram_{timestamp}.md"
        
        filepath = os.path.join(self.output_dir, filename)
        
        # Add header
        header = f"""# LangGraph Chatbot Flow Diagram
Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

"""
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(header)
            f.write(content)
        
        print(f"📊 Diagram saved to: {filepath}")
        return filepath
    
    def generate_all_diagrams(self) -> List[str]:
        """
        Generate and save all diagrams
        
        Returns:
            List of saved file paths
        """
        saved_files = []
        
        # Generate chatbot flow
        diagram = self.generate_chatbot_flow_diagram()
        filepath = self.save_diagram(diagram, "chatbot_flow.md")
        saved_files.append(filepath)
        
        # Generate tool flow
        diagram = self.generate_tool_flow_diagram()
        filepath = self.save_diagram(diagram, "tool_flow.md")
        saved_files.append(filepath)
        
        # Generate state diagram
        diagram = self.generate_state_diagram()
        filepath = self.save_diagram(diagram, "state_diagram.md")
        saved_files.append(filepath)
        
        # Generate API response diagram
        diagram = self.generate_api_response_diagram()
        filepath = self.save_diagram(diagram, "api_response_flow.md")
        saved_files.append(filepath)
        
        return saved_files
    
    def print_diagram(self, diagram_type: str = "chatbot"):
        """
        Print diagram to console
        
        Args:
            diagram_type: Type of diagram to print ('chatbot', 'tool', 'state', 'api')
        """
        if diagram_type == "chatbot":
            print(self.generate_chatbot_flow_diagram())
        elif diagram_type == "tool":
            print(self.generate_tool_flow_diagram())
        elif diagram_type == "state":
            print(self.generate_state_diagram())
        elif diagram_type == "api":
            print(self.generate_api_response_diagram())


def generate_flow_diagram():
    """Generate and display chatbot flow diagram"""
    generator = LangGraphDiagram()
    print("\n" + "="*60)
    print("  LANGGRAPH CHATBOT FLOW DIAGRAM")
    print("="*60 + "\n")
    generator.print_diagram("chatbot")


if __name__ == "__main__":
    generator = LangGraphDiagram()
    print("\n" + "="*60)
    print("  LANGGRAPH CHATBOT FLOW DIAGRAMS")
    print("  Generating and saving all diagrams...")
    print("="*60 + "\n")
    
    saved_files = generator.generate_all_diagrams()
    
    print("\n" + "="*60)
    print("  ALL DIAGRAMS SAVED SUCCESSFULLY!")
    print("="*60)
    print(f"\n📁 Files saved in: {generator.output_dir}")
    for f in saved_files:
        print(f"   - {os.path.basename(f)}")
