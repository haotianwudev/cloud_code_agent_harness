"""
Workflow Canvas UI - Visual workflow editor with drag-and-drop

Usage:
    python canvas_ui.py [workflow.json]
"""
import json
import sys
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
from pathlib import Path
from typing import Optional
import threading
from datetime import datetime

# Import skills to populate registry
import skills  # noqa: F401
from harness.registry import registry
from harness.workflow import WorkflowDef
from harness.runner import WorkflowRunner


class WorkflowNode:
    """Visual representation of a workflow node"""
    WIDTH = 180
    HEIGHT = 80
    
    def __init__(self, canvas, node_id: str, skill_id: str, display_name: str, x: float, y: float):
        self.canvas = canvas
        self.node_id = node_id
        self.skill_id = skill_id
        self.display_name = display_name
        self.x = x
        self.y = y
        self.selected = False
        self.status = "idle"  # idle, running, completed, error
        
        # Create visual elements
        self.rect = canvas.create_rectangle(
            x, y, x + self.WIDTH, y + self.HEIGHT,
            fill="#4A90E2", outline="#2E5C8A", width=2,
            tags=("node", node_id)
        )
        self.title = canvas.create_text(
            x + self.WIDTH / 2, y + 20,
            text=display_name, fill="white", font=("Arial", 10, "bold"),
            tags=("node", node_id)
        )
        self.skill_text = canvas.create_text(
            x + self.WIDTH / 2, y + 45,
            text=f"skill: {skill_id}", fill="#E0E0E0", font=("Arial", 8),
            tags=("node", node_id)
        )
        self.id_text = canvas.create_text(
            x + self.WIDTH / 2, y + 65,
            text=f"id: {node_id}", fill="#B0B0B0", font=("Arial", 7),
            tags=("node", node_id)
        )
    
    def move(self, dx: float, dy: float):
        """Move node by delta"""
        self.x += dx
        self.y += dy
        self.canvas.move(self.rect, dx, dy)
        self.canvas.move(self.title, dx, dy)
        self.canvas.move(self.skill_text, dx, dy)
        self.canvas.move(self.id_text, dx, dy)
    
    def set_selected(self, selected: bool):
        """Update visual selection state"""
        self.selected = selected
        self._update_color()
    
    def set_status(self, status: str):
        """Update node execution status"""
        self.status = status
        self._update_color()
    
    def _update_color(self):
        """Update node color based on status and selection"""
        if self.selected:
            color = "#FF6B6B"
            outline = "#C92A2A"
            width = 3
        elif self.status == "running":
            color = "#FFA500"
            outline = "#FF8C00"
            width = 3
        elif self.status == "completed":
            color = "#51CF66"
            outline = "#37B24D"
            width = 2
        elif self.status == "error":
            color = "#FF6B6B"
            outline = "#C92A2A"
            width = 2
        else:  # idle
            color = "#4A90E2"
            outline = "#2E5C8A"
            width = 2
        
        self.canvas.itemconfig(self.rect, fill=color, outline=outline, width=width)
    
    def contains_point(self, x: float, y: float) -> bool:
        """Check if point is inside node"""
        return (self.x <= x <= self.x + self.WIDTH and 
                self.y <= y <= self.y + self.HEIGHT)
    
    def get_center(self) -> tuple[float, float]:
        """Get center coordinates"""
        return (self.x + self.WIDTH / 2, self.y + self.HEIGHT / 2)
    
    def delete(self):
        """Remove from canvas"""
        self.canvas.delete(self.rect)
        self.canvas.delete(self.title)
        self.canvas.delete(self.skill_text)
        self.canvas.delete(self.id_text)


class WorkflowEdge:
    """Visual representation of a workflow edge"""
    
    def __init__(self, canvas, from_node: WorkflowNode, to_node: WorkflowNode):
        self.canvas = canvas
        self.from_node = from_node
        self.to_node = to_node
        self.line = None
        self.arrow = None
        self.update()
    
    def update(self):
        """Redraw edge based on current node positions"""
        x1, y1 = self.from_node.get_center()
        x2, y2 = self.to_node.get_center()
        
        if self.line:
            self.canvas.delete(self.line)
            self.canvas.delete(self.arrow)
        
        self.line = self.canvas.create_line(
            x1, y1, x2, y2,
            fill="#666", width=2, arrow=tk.LAST,
            tags="edge"
        )
        self.canvas.tag_lower("edge")
    
    def delete(self):
        """Remove from canvas"""
        if self.line:
            self.canvas.delete(self.line)
            self.canvas.delete(self.arrow)


class WorkflowCanvas(tk.Frame):
    """Main canvas widget for workflow editing"""
    
    def __init__(self, parent):
        super().__init__(parent)
        self.nodes: dict[str, WorkflowNode] = {}
        self.edges: list[WorkflowEdge] = []
        self.selected_node: Optional[WorkflowNode] = None
        self.drag_start = None
        self.workflow_file: Optional[Path] = None
        
        self._create_widgets()
        self._bind_events()
    
    def _create_widgets(self):
        """Create canvas and scrollbars"""
        # Canvas
        self.canvas = tk.Canvas(self, bg="#F5F5F5", width=1200, height=800)
        self.canvas.pack(fill=tk.BOTH, expand=True)
        
        # Grid
        self._draw_grid()
    
    def _draw_grid(self):
        """Draw background grid"""
        for x in range(0, 2000, 50):
            self.canvas.create_line(x, 0, x, 2000, fill="#E0E0E0", tags="grid")
        for y in range(0, 2000, 50):
            self.canvas.create_line(0, y, 2000, y, fill="#E0E0E0", tags="grid")
        self.canvas.tag_lower("grid")
    
    def _bind_events(self):
        """Bind mouse events"""
        self.canvas.bind("<Button-1>", self._on_click)
        self.canvas.bind("<B1-Motion>", self._on_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self.canvas.bind("<Delete>", self._on_delete)
    
    def _on_click(self, event):
        """Handle mouse click"""
        x, y = event.x, event.y
        
        # Find clicked node
        clicked_node = None
        for node in self.nodes.values():
            if node.contains_point(x, y):
                clicked_node = node
                break
        
        # Update selection
        if self.selected_node:
            self.selected_node.set_selected(False)
        
        if clicked_node:
            clicked_node.set_selected(True)
            self.selected_node = clicked_node
            self.drag_start = (x, y)
        else:
            self.selected_node = None
            self.drag_start = None
    
    def _on_drag(self, event):
        """Handle mouse drag"""
        if self.selected_node and self.drag_start:
            dx = event.x - self.drag_start[0]
            dy = event.y - self.drag_start[1]
            
            self.selected_node.move(dx, dy)
            self.drag_start = (event.x, event.y)
            
            # Update connected edges
            self._update_edges()
    
    def _on_release(self, event):
        """Handle mouse release"""
        self.drag_start = None
    
    def _on_delete(self, event):
        """Handle delete key"""
        if self.selected_node:
            self.delete_node(self.selected_node.node_id)
    
    def _update_edges(self):
        """Redraw all edges"""
        for edge in self.edges:
            edge.update()
    
    def add_node(self, node_id: str, skill_id: str, display_name: str, x: float = 100, y: float = 100):
        """Add a new node to canvas"""
        if node_id in self.nodes:
            messagebox.showerror("Error", f"Node '{node_id}' already exists")
            return
        
        node = WorkflowNode(self.canvas, node_id, skill_id, display_name, x, y)
        self.nodes[node_id] = node
    
    def delete_node(self, node_id: str):
        """Remove node and connected edges"""
        if node_id not in self.nodes:
            return
        
        # Remove connected edges
        self.edges = [e for e in self.edges 
                     if e.from_node.node_id != node_id and e.to_node.node_id != node_id]
        
        # Remove node
        self.nodes[node_id].delete()
        del self.nodes[node_id]
        
        if self.selected_node and self.selected_node.node_id == node_id:
            self.selected_node = None
        
        self._update_edges()
    
    def add_edge(self, from_id: str, to_id: str):
        """Add edge between nodes"""
        if from_id not in self.nodes or to_id not in self.nodes:
            return
        
        edge = WorkflowEdge(self.canvas, self.nodes[from_id], self.nodes[to_id])
        self.edges.append(edge)
    
    def clear(self):
        """Clear all nodes and edges"""
        for node in list(self.nodes.values()):
            node.delete()
        for edge in self.edges:
            edge.delete()
        self.nodes.clear()
        self.edges.clear()
        self.selected_node = None
    
    def load_workflow(self, workflow: WorkflowDef):
        """Load workflow from definition"""
        self.clear()
        
        # Create nodes in grid layout
        cols = 3
        for i, node_def in enumerate(workflow.nodes):
            row = i // cols
            col = i % cols
            x = 100 + col * 250
            y = 100 + row * 150
            self.add_node(node_def.id, node_def.skill_id, node_def.display_name, x, y)
        
        # Create edges
        for edge_def in workflow.edges:
            self.add_edge(edge_def.from_node, edge_def.to_node)
    
    def reset_node_status(self):
        """Reset all nodes to idle status"""
        for node in self.nodes.values():
            node.set_status("idle")
    
    def set_node_status(self, node_id: str, status: str):
        """Update node status"""
        if node_id in self.nodes:
            self.nodes[node_id].set_status(status)


class WorkflowEditor(tk.Tk):
    """Main application window"""
    
    def __init__(self):
        super().__init__()
        self.title("Workflow Canvas Editor")
        self.geometry("1600x900")
        
        self.canvas_widget = None
        self.current_workflow = None
        self.is_running = False
        self._create_menu()
        self._create_toolbar()
        self._create_main_area()
        self._create_sidebar()
    
    def _create_menu(self):
        """Create menu bar"""
        menubar = tk.Menu(self)
        self.config(menu=menubar)
        
        # File menu
        file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="File", menu=file_menu)
        file_menu.add_command(label="Open Workflow...", command=self._open_workflow)
        file_menu.add_command(label="Save", command=self._save_workflow)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.quit)
    
    def _create_toolbar(self):
        """Create toolbar"""
        toolbar = ttk.Frame(self)
        toolbar.pack(side=tk.TOP, fill=tk.X, padx=5, pady=5)
        
        ttk.Button(toolbar, text="Open", command=self._open_workflow).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="Clear", command=self._clear_canvas).pack(side=tk.LEFT, padx=2)
        ttk.Label(toolbar, text="  |  ").pack(side=tk.LEFT)
        
        self.run_button = ttk.Button(toolbar, text="▶ Run Workflow", command=self._run_workflow, state=tk.DISABLED)
        self.run_button.pack(side=tk.LEFT, padx=2)
        
        self.stop_button = ttk.Button(toolbar, text="⬛ Stop", command=self._stop_workflow, state=tk.DISABLED)
        self.stop_button.pack(side=tk.LEFT, padx=2)
        
        ttk.Label(toolbar, text="  |  ").pack(side=tk.LEFT)
        ttk.Label(toolbar, text="Click to select • Drag to move • Delete key to remove").pack(side=tk.LEFT, padx=10)
    
    def _create_main_area(self):
        """Create main area with canvas and log panel"""
        main_paned = ttk.PanedWindow(self, orient=tk.VERTICAL)
        main_paned.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        # Canvas area
        self.canvas_widget = WorkflowCanvas(main_paned)
        main_paned.add(self.canvas_widget, weight=3)
        
        # Log panel
        log_frame = ttk.LabelFrame(main_paned, text="Execution Log", padding=5)
        main_paned.add(log_frame, weight=1)
        
        # Log text widget
        self.log_text = scrolledtext.ScrolledText(
            log_frame, 
            height=10, 
            bg="#1E1E1E", 
            fg="#D4D4D4",
            font=("Consolas", 9),
            wrap=tk.WORD
        )
        self.log_text.pack(fill=tk.BOTH, expand=True)
        
        # Configure log tags for colors
        self.log_text.tag_config("info", foreground="#4A90E2")
        self.log_text.tag_config("success", foreground="#51CF66")
        self.log_text.tag_config("error", foreground="#FF6B6B")
        self.log_text.tag_config("warning", foreground="#FFA500")
        self.log_text.tag_config("timestamp", foreground="#888888")
    
    def _create_sidebar(self):
        """Create sidebar with skill list"""
        sidebar = ttk.Frame(self, width=250)
        sidebar.pack(side=tk.RIGHT, fill=tk.Y, padx=5, pady=5)
        sidebar.pack_propagate(False)
        
        ttk.Label(sidebar, text="Available Skills", font=("Arial", 12, "bold")).pack(pady=10)
        
        # Skill list
        list_frame = ttk.Frame(sidebar)
        list_frame.pack(fill=tk.BOTH, expand=True)
        
        scrollbar = ttk.Scrollbar(list_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.skill_listbox = tk.Listbox(list_frame, yscrollcommand=scrollbar.set)
        self.skill_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=self.skill_listbox.yview)
        
        # Populate skills
        for skill_id in sorted(registry.all().keys()):
            self.skill_listbox.insert(tk.END, skill_id)
        
        ttk.Button(sidebar, text="Add Selected Skill", command=self._add_skill_node).pack(pady=10)
    
    def _open_workflow(self):
        """Open workflow file"""
        filename = filedialog.askopenfilename(
            title="Open Workflow",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")]
        )
        if filename:
            try:
                workflow = WorkflowDef.from_file(filename)
                self.current_workflow = workflow
                self.canvas_widget.load_workflow(workflow)
                self.canvas_widget.workflow_file = Path(filename)
                self.title(f"Workflow Canvas Editor - {Path(filename).name}")
                self.run_button.config(state=tk.NORMAL)
                self._log("Workflow loaded successfully", "success")
            except Exception as e:
                messagebox.showerror("Error", f"Failed to load workflow:\n{e}")
                self._log(f"Error loading workflow: {e}", "error")
    
    def _save_workflow(self):
        """Save current workflow"""
        messagebox.showinfo("Save", "Save functionality not yet implemented")
    
    def _clear_canvas(self):
        """Clear canvas"""
        if messagebox.askyesno("Clear Canvas", "Remove all nodes and edges?"):
            self.canvas_widget.clear()
            self.current_workflow = None
            self.run_button.config(state=tk.DISABLED)
            self._log("Canvas cleared", "info")
    
    def _add_skill_node(self):
        """Add selected skill as new node"""
        selection = self.skill_listbox.curselection()
        if not selection:
            messagebox.showwarning("No Selection", "Please select a skill first")
            return
        
        skill_id = self.skill_listbox.get(selection[0])
        skill_cls = registry.get(skill_id)
        
        # Generate unique node ID
        counter = 1
        while f"node_{counter}" in self.canvas_widget.nodes:
            counter += 1
        node_id = f"node_{counter}"
        
        # Add node at center
        self.canvas_widget.add_node(
            node_id, skill_id, skill_cls.meta.display_name,
            x=400 + (counter * 20), y=200 + (counter * 20)
        )
        self._log(f"Added node: {node_id} ({skill_id})", "info")
    
    def _log(self, message: str, level: str = "info"):
        """Add message to log with timestamp"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_text.insert(tk.END, f"[{timestamp}] ", "timestamp")
        self.log_text.insert(tk.END, f"{message}\n", level)
        self.log_text.see(tk.END)
        self.log_text.update()
    
    def _run_workflow(self):
        """Execute the current workflow"""
        if not self.current_workflow:
            messagebox.showwarning("No Workflow", "Please load a workflow first")
            return
        
        if self.is_running:
            return
        
        self.is_running = True
        self.run_button.config(state=tk.DISABLED)
        self.stop_button.config(state=tk.NORMAL)
        
        # Reset node status
        self.canvas_widget.reset_node_status()
        
        # Clear log
        self.log_text.delete(1.0, tk.END)
        self._log("=" * 60, "info")
        self._log(f"Starting workflow: {self.current_workflow.name}", "info")
        self._log(f"Nodes: {len(self.current_workflow.nodes)}", "info")
        self._log("=" * 60, "info")
        
        # Run in separate thread
        thread = threading.Thread(target=self._execute_workflow, daemon=True)
        thread.start()
    
    def _execute_workflow(self):
        """Execute workflow in background thread"""
        try:
            def progress_callback(msg: str):
                # Parse message to update node status
                if "Starting" in msg:
                    node_id = msg.split("[")[1].split("]")[0]
                    self.after(0, lambda: self.canvas_widget.set_node_status(node_id, "running"))
                    self.after(0, lambda: self._log(msg, "info"))
                elif "Done in" in msg:
                    node_id = msg.split("[")[1].split("]")[0]
                    self.after(0, lambda: self.canvas_widget.set_node_status(node_id, "completed"))
                    self.after(0, lambda: self._log(msg, "success"))
                else:
                    self.after(0, lambda: self._log(msg, "info"))
            
            runner = WorkflowRunner(self.current_workflow, progress_cb=progress_callback)
            all_outputs = runner.run()
            
            # Display results
            self.after(0, lambda: self._log("=" * 60, "info"))
            self.after(0, lambda: self._log("Workflow completed successfully!", "success"))
            self.after(0, lambda: self._log("=" * 60, "info"))
            self.after(0, lambda: self._log("Results:", "info"))
            
            for node in self.current_workflow.nodes:
                outputs = all_outputs.get(node.id, {})
                self.after(0, lambda n=node.display_name, nid=node.id: 
                          self._log(f"  {n} ({nid}):", "info"))
                for k, v in outputs.items():
                    self.after(0, lambda key=k, val=v: 
                              self._log(f"    {key}: {val!r}", "success"))
            
            # Show final result
            if self.current_workflow.nodes:
                last_node = self.current_workflow.nodes[-1]
                last_outputs = all_outputs.get(last_node.id, {})
                if last_outputs:
                    first_key = next(iter(last_outputs))
                    self.after(0, lambda: self._log("=" * 60, "info"))
                    self.after(0, lambda val=last_outputs[first_key]: 
                              self._log(f"Final result: {val!r}", "success"))
            
        except Exception as e:
            self.after(0, lambda: self._log("=" * 60, "error"))
            self.after(0, lambda: self._log(f"Workflow failed: {e}", "error"))
            self.after(0, lambda: self._log("=" * 60, "error"))
            
            # Mark nodes as error
            for node_id in self.canvas_widget.nodes:
                if self.canvas_widget.nodes[node_id].status == "running":
                    self.after(0, lambda nid=node_id: 
                              self.canvas_widget.set_node_status(nid, "error"))
        
        finally:
            self.after(0, self._workflow_finished)
    
    def _stop_workflow(self):
        """Stop workflow execution"""
        self._log("Stop requested (not fully implemented)", "warning")
        self._workflow_finished()
    
    def _workflow_finished(self):
        """Cleanup after workflow execution"""
        self.is_running = False
        self.run_button.config(state=tk.NORMAL)
        self.stop_button.config(state=tk.DISABLED)


def main():
    """Entry point"""
    app = WorkflowEditor()
    
    # Load workflow from command line if provided
    if len(sys.argv) > 1:
        try:
            workflow = WorkflowDef.from_file(sys.argv[1])
            app.current_workflow = workflow
            app.canvas_widget.load_workflow(workflow)
            app.canvas_widget.workflow_file = Path(sys.argv[1])
            app.title(f"Workflow Canvas Editor - {Path(sys.argv[1]).name}")
            app.run_button.config(state=tk.NORMAL)
            app._log("Workflow loaded from command line", "success")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to load workflow:\n{e}")
            app._log(f"Error loading workflow: {e}", "error")
    
    app.mainloop()


if __name__ == "__main__":
    main()
