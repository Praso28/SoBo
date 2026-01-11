"""
Main Entry Point - Command-Driven Agentic Content System

Supports three operational modes:
1. Manual: python main.py (full interactive approval)
2. Semi-autonomous: python main.py --auto-plan --ask-approval
3. Delegated: python main.py --delegate "topic" (future)

Architecture: Command → Agent → Approval → Executor

PHASE 1 COMPLETE: Typed Contracts
All agents now use dataclasses from core/schemas.py:
- PlannerAgent returns Plan
- CreatorAgent returns Content
- RendererAgent returns RenderResult
- PublisherAgent returns PublishResult
- ObserverAgent returns Observation
- Orchestrator returns PipelineResult

This eliminates dict chaos and enables type-safe refactoring.
See: ARCHITECTURE.md, ROADMAP.md for details.
"""

import argparse
import sys
import json
from pathlib import Path
from core.command import Command
from core.orchestrator import Orchestrator
from core.context import RunContext
from core.schemas import PipelineResult, ExecutionStatus
from logger import logger


def parse_arguments():
    """Parse command-line arguments"""
    parser = argparse.ArgumentParser(
        description='Agentic Content System - Human-in-the-Loop Multi-Platform Publisher',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Manual mode (default) - full interactive control
  python main.py
  
  # Semi-autonomous - auto-plan with approval gates
  python main.py --auto-plan --ask-approval
  
  # Specify platform and topic
  python main.py --platform youtube --topic "motivation"
  
  # Use specific quote file
  python main.py --quote-file "quotes/1.txt"
  
  # Legacy script mode
  python legacy/script.py

Environment Variables:
  PG_HOST, PG_PORT, PG_DATABASE, PG_USER, PG_PASSWORD - PostgreSQL config
        """
    )
    
    # Mode flags
    parser.add_argument('--auto-plan', action='store_true',
                       help='Automatically generate plan without user input')
    parser.add_argument('--ask-approval', action='store_true',
                       help='Require approval at each stage (recommended)')
    parser.add_argument('--no-approval', action='store_true',
                       help='Skip approval gates (DANGEROUS - use with caution)')
    
    # Content configuration
    parser.add_argument('--platform', type=str, default='youtube',
                       choices=['youtube', 'instagram', 'linkedin'],
                       help='Target platform for publishing')
    parser.add_argument('--topic', type=str, default='life',
                       help='Content topic/theme')
    parser.add_argument('--quote-file', type=str,
                       help='Path to quote file (e.g., quotes/1.txt)')
    parser.add_argument('--style', type=str, default='minimal',
                       choices=['minimal', 'vibrant', 'elegant'],
                       help='Visual style for content')
    
    # System configuration
    parser.add_argument('--daily-limit', type=int, default=2,
                       help='Maximum posts per day (default: 2)')
    parser.add_argument('--run-id', type=str,
                       help='Custom run ID for tracking (auto-generated if omitted)')
    parser.add_argument('--dry-run', action='store_true',
                       help='Simulate without executing (stops before executor)')
    
    # Output options
    parser.add_argument('--output-json', type=str,
                       help='Save result to JSON file')
    parser.add_argument('--verbose', '-v', action='store_true',
                       help='Enable verbose logging')
    
    return parser.parse_args()


def load_quote(quote_file_path: str) -> dict:
    """Load quote from text file"""
    try:
        path = Path(quote_file_path)
        if not path.exists():
            raise FileNotFoundError(f"Quote file not found: {quote_file_path}")
        
        text = path.read_text(encoding='utf-8').strip()
        
        # Simple parsing - first line is quote, second line is author if available
        lines = [line.strip() for line in text.split('\n') if line.strip()]
        
        if len(lines) >= 2:
            return {"text": lines[0], "author": lines[1]}
        else:
            return {"text": lines[0], "author": "Unknown"}
    
    except Exception as e:
        logger.error(f"Failed to load quote file: {e}")
        raise


def build_command_from_args(args) -> Command:
    """Construct Command object from CLI arguments"""
    
    # Load quote if specified
    quote = None
    if args.quote_file:
        quote = load_quote(args.quote_file)
    
    # Determine approval requirement
    approval_required = not args.no_approval  # Default True unless --no-approval
    if args.ask_approval:
        approval_required = True
    
    command = Command(
        intent="publish_content",
        payload={
            "platform": args.platform,
            "topic": args.topic,
            "format": "short_video",
            "style": args.style
        },
        constraints={
            "approval_required": approval_required,
            "daily_limit": args.daily_limit,
            "dry_run": args.dry_run
        },
        context={
            "quote": quote,
            "style": args.style,
            "platform": args.platform,
            "posting_history": []  # TODO: Load from database
        }
    )
    
    # Set custom run_id if provided
    if args.run_id:
        command.run_id = args.run_id
    else:
        command.run_id = RunContext.generate_run_id()
    
    return command


def interactive_mode():
    """Interactive CLI mode for manual control"""
    print("="*60)
    print("AGENTIC CONTENT SYSTEM - INTERACTIVE MODE")
    print("="*60)
    print()
    
    # Platform selection
    print("Select platform:")
    print("  1. YouTube")
    print("  2. Instagram (coming soon)")
    print("  3. LinkedIn (coming soon)")
    platform_choice = input("Choice [1]: ").strip() or "1"
    
    platform_map = {"1": "youtube", "2": "instagram", "3": "linkedin"}
    platform = platform_map.get(platform_choice, "youtube")
    
    # Topic input
    topic = input("Enter topic [life]: ").strip() or "life"
    
    # Quote file input
    quote_file = input("Quote file path (or Enter to skip): ").strip()
    quote = load_quote(quote_file) if quote_file else None
    
    # Style selection
    print("\nSelect visual style:")
    print("  1. Minimal")
    print("  2. Vibrant")
    print("  3. Elegant")
    style_choice = input("Choice [1]: ").strip() or "1"
    
    style_map = {"1": "minimal", "2": "vibrant", "3": "elegant"}
    style = style_map.get(style_choice, "minimal")
    
    # Approval confirmation
    approval = input("\nRequire approval at each stage? [Y/n]: ").strip().lower()
    approval_required = approval != 'n'
    
    print()
    print("-"*60)
    print(f"Platform: {platform}")
    print(f"Topic: {topic}")
    print(f"Style: {style}")
    print(f"Quote: {quote['text'][:50] + '...' if quote else 'None'}")
    print(f"Approval: {'Enabled' if approval_required else 'Disabled'}")
    print("-"*60)
    
    confirm = input("\nProceed? [Y/n]: ").strip().lower()
    if confirm == 'n':
        print("Cancelled")
        sys.exit(0)
    
    # Build command
    command = Command(
        intent="publish_content",
        payload={
            "platform": platform,
            "topic": topic,
            "format": "short_video",
            "style": style
        },
        constraints={
            "approval_required": approval_required,
            "daily_limit": 2,
            "dry_run": False
        },
        context={
            "quote": quote,
            "style": style,
            "platform": platform,
            "posting_history": []
        }
    )
    command.run_id = RunContext.generate_run_id()
    
    return command


def main():
    """Main entry point"""
    args = parse_arguments()
    
    # Setup logging
    if args.verbose:
        logger.setLevel("DEBUG")
    
    logger.info("Starting agentic content system", extra={
        'mode': 'auto' if args.auto_plan else 'interactive'
    })
    
    try:
        # Build command
        if args.auto_plan or args.quote_file or args.platform != 'youtube':
            # Use CLI arguments
            command = build_command_from_args(args)
        else:
            # Interactive mode
            command = interactive_mode()
        
        logger.info(f"Executing command", extra={
            'run_id': command.run_id,
            'intent': command.intent,
            'platform': command.context.get('platform')
        })
        
        # Execute through orchestrator
        orchestrator = Orchestrator()
        result: PipelineResult = orchestrator.run(
            initial_data=command.context,
            approval_required=command.constraints.get('approval_required', True),
            dry_run=command.constraints.get('dry_run', False)
        )
        
        # Display result
        print("\n" + "="*60)
        print("EXECUTION RESULT")
        print("="*60)
        
        # Convert to dict for display
        result_dict = result.to_dict()
        print(json.dumps(result_dict, indent=2, default=str))
        
        print("="*60)
        
        # Display summary
        print("\nSUMMARY:")
        print(f"  Run ID: {result.run_id}")
        print(f"  Status: {result.status.value}")
        if result.publish_result and result.publish_result.post_url:
            print(f"  URL: {result.publish_result.post_url}")
        if result.failed_stage:
            print(f"  Failed at: {result.failed_stage}")
            print(f"  Error: {result.error}")
        print("="*60)
        
        # Save to file if requested
        if args.output_json:
            output_path = Path(args.output_json)
            output_path.write_text(json.dumps(result_dict, indent=2, default=str))
            print(f"\nResult saved to: {args.output_json}")
        
        logger.info("Execution completed", extra={
            'run_id': command.run_id,
            'status': result.status.value
        })
        
        # Exit with appropriate code
        if result.status == ExecutionStatus.SUCCESS:
            sys.exit(0)
        elif result.status in [ExecutionStatus.SIMULATED, ExecutionStatus.REJECTED]:
            sys.exit(0)  # Not an error
        else:
            sys.exit(1)  # Failed
        
    except KeyboardInterrupt:
        print("\n\nInterrupted by user")
        logger.warning("Execution interrupted")
        sys.exit(130)
    
    except Exception as e:
        print(f"\nError: {e}")
        logger.error(f"Execution failed: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
